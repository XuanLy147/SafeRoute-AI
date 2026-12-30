package com.comeforfood.saferoute.core.network;

import android.content.ContentResolver;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Matrix;
import android.net.Uri;
import androidx.annotation.NonNull;
import androidx.exifinterface.media.ExifInterface;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;
import okhttp3.MediaType;
import okhttp3.MultipartBody;
import okhttp3.RequestBody;
import okio.BufferedSink;

/**
 * Prepares a report photo for upload on OkHttp's worker thread:
 * bounded decode, EXIF orientation applied, long side ≤ {@link #MAX_EDGE}px, re-encoded
 * as JPEG. Re-encoding drops all source metadata (including GPS), and keeps phone
 * photos well under the server's 5 MiB limit. Never substitutes a sample asset.
 */
public final class ImageUpload {
    public static final int MAX_EDGE = 1600;
    static final int MAX_BYTES = 5 * 1024 * 1024;
    private static final int MAX_SOURCE_BYTES = 40 * 1024 * 1024;

    private ImageUpload() {}

    /** Opens a fresh stream over the same source each time it is called. */
    public interface Source { InputStream open() throws IOException; }

    public static MultipartBody.Part part(ContentResolver resolver, Uri uri) {
        String type = resolver.getType(uri);
        if (!Arrays.asList("image/jpeg", "image/png", "image/webp").contains(type))
            throw new IllegalArgumentException("Chỉ hỗ trợ JPEG, PNG, WEBP.");
        return part(new RequestBody() {
            @Override public MediaType contentType() { return MediaType.get("image/jpeg"); }
            @Override public boolean isOneShot() { return true; }
            @Override public void writeTo(@NonNull BufferedSink sink) throws IOException {
                sink.write(encode(() -> {
                    InputStream stream = resolver.openInputStream(uri);
                    if (stream == null) throw new IOException("Ảnh không đọc được");
                    return stream;
                }));
            }
        });
    }

    /** A photo already prepared by {@link #encode}. */
    public static MultipartBody.Part part(byte[] jpeg) { return part(RequestBody.create(jpeg, MediaType.get("image/jpeg"))); }

    private static MultipartBody.Part part(RequestBody body) {
        return MultipartBody.Part.createFormData("file", "report.jpg", body);
    }

    /** Decode, orient, downscale and JPEG-encode. Throws IOException for unreadable input. */
    public static byte[] encode(Source source) throws IOException {
        BitmapFactory.Options bounds = new BitmapFactory.Options();
        bounds.inJustDecodeBounds = true;
        try (InputStream in = limited(source.open())) { BitmapFactory.decodeStream(in, null, bounds); }
        if (bounds.outWidth <= 0 || bounds.outHeight <= 0) throw new IOException("Ảnh không đọc được");

        BitmapFactory.Options options = new BitmapFactory.Options();
        options.inSampleSize = sampleSize(bounds.outWidth, bounds.outHeight);
        Bitmap decoded;
        try (InputStream in = limited(source.open())) { decoded = BitmapFactory.decodeStream(in, null, options); }
        if (decoded == null) throw new IOException("Ảnh không đọc được");

        int orientation;
        try (InputStream in = source.open()) {
            orientation = new ExifInterface(in).getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL);
        } catch (IOException | RuntimeException noExif) {
            orientation = ExifInterface.ORIENTATION_NORMAL;
        }
        Matrix matrix = orientationMatrix(orientation);
        float scale = Math.min(1f, (float) MAX_EDGE / Math.max(decoded.getWidth(), decoded.getHeight()));
        if (scale < 1f) matrix.postScale(scale, scale);
        Bitmap oriented = matrix.isIdentity() ? decoded
                : Bitmap.createBitmap(decoded, 0, 0, decoded.getWidth(), decoded.getHeight(), matrix, true);
        try {
            for (int quality = 85; quality >= 55; quality -= 10) {
                ByteArrayOutputStream out = new ByteArrayOutputStream();
                if (!oriented.compress(Bitmap.CompressFormat.JPEG, quality, out)) throw new IOException("Không nén được ảnh");
                if (out.size() <= MAX_BYTES) return out.toByteArray();
            }
            throw new IOException("Ảnh vượt 5 MiB sau khi nén");
        } finally {
            if (oriented != decoded) oriented.recycle();
            decoded.recycle();
        }
    }

    /** Largest power of two that keeps the decoded long side at or above MAX_EDGE. */
    static int sampleSize(int width, int height) {
        int longest = Math.max(width, height), sample = 1;
        while (longest / (sample * 2) >= MAX_EDGE) sample *= 2;
        return sample;
    }

    static Matrix orientationMatrix(int orientation) {
        Matrix m = new Matrix();
        switch (orientation) {
            case ExifInterface.ORIENTATION_ROTATE_90: m.postRotate(90); break;
            case ExifInterface.ORIENTATION_ROTATE_180: m.postRotate(180); break;
            case ExifInterface.ORIENTATION_ROTATE_270: m.postRotate(270); break;
            case ExifInterface.ORIENTATION_FLIP_HORIZONTAL: m.postScale(-1, 1); break;
            case ExifInterface.ORIENTATION_FLIP_VERTICAL: m.postScale(1, -1); break;
            case ExifInterface.ORIENTATION_TRANSPOSE: m.postRotate(90); m.postScale(-1, 1); break;
            case ExifInterface.ORIENTATION_TRANSVERSE: m.postRotate(270); m.postScale(-1, 1); break;
            default: break;
        }
        return m;
    }

    /** Refuses absurdly large sources instead of reading them into memory. */
    private static InputStream limited(InputStream in) {
        return new java.io.FilterInputStream(in) {
            private long read;
            private void count(long n) throws IOException {
                if (n > 0 && (read += n) > MAX_SOURCE_BYTES) throw new IOException("Ảnh quá lớn");
            }
            @Override public int read() throws IOException { int b = super.read(); if (b >= 0) count(1); return b; }
            @Override public int read(@NonNull byte[] b, int off, int len) throws IOException { int n = super.read(b, off, len); count(n); return n; }
        };
    }
}
