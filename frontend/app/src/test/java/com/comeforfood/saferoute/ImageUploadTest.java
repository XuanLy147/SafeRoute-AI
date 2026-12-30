package com.comeforfood.saferoute;

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import androidx.exifinterface.media.ExifInterface;
import com.comeforfood.saferoute.core.network.ImageUpload;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;
import static org.junit.Assert.*;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
public class ImageUploadTest {
    private static byte[] jpeg(int w, int h) {
        Bitmap bitmap = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
        bitmap.eraseColor(0xFF808890);
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        bitmap.compress(Bitmap.CompressFormat.JPEG, 95, out);
        return out.toByteArray();
    }

    private static BitmapFactory.Options bounds(byte[] data) {
        BitmapFactory.Options o = new BitmapFactory.Options();
        o.inJustDecodeBounds = true;
        BitmapFactory.decodeByteArray(data, 0, data.length, o);
        return o;
    }

    @Test public void largePhotoIsDownscaledToJpegWithinLimit() throws Exception {
        byte[] source = jpeg(4000, 3000);
        byte[] out = ImageUpload.encode(() -> new ByteArrayInputStream(source));
        BitmapFactory.Options o = bounds(out);
        assertEquals(ImageUpload.MAX_EDGE, Math.max(o.outWidth, o.outHeight));
        assertEquals(1200, Math.min(o.outWidth, o.outHeight));
        assertEquals("image/jpeg", o.outMimeType);
        assertTrue(out.length < 5 * 1024 * 1024);
    }

    @Test public void smallPhotoIsNotUpscaled() throws Exception {
        byte[] source = jpeg(800, 600);
        BitmapFactory.Options o = bounds(ImageUpload.encode(() -> new ByteArrayInputStream(source)));
        assertEquals(800, o.outWidth);
        assertEquals(600, o.outHeight);
    }

    @Test public void exifRotationIsAppliedAndGpsIsStripped() throws Exception {
        File file = File.createTempFile("exif", ".jpg");
        try {
            Files.write(file.toPath(), jpeg(1200, 800));
            ExifInterface exif = new ExifInterface(file.getAbsolutePath());
            exif.setAttribute(ExifInterface.TAG_ORIENTATION, String.valueOf(ExifInterface.ORIENTATION_ROTATE_90));
            exif.setLatLong(10.7626, 106.6602);
            exif.saveAttributes();
            byte[] source = Files.readAllBytes(file.toPath());
            assertNotNull("Fixture must carry GPS for this test to mean anything",
                    new ExifInterface(new ByteArrayInputStream(source)).getLatLong());

            byte[] out = ImageUpload.encode(() -> new ByteArrayInputStream(source));
            BitmapFactory.Options o = bounds(out);
            assertEquals("Portrait after applying 90° EXIF rotation", 800, o.outWidth);
            assertEquals(1200, o.outHeight);
            ExifInterface result = new ExifInterface(new ByteArrayInputStream(out));
            assertNull("Location metadata must not leave the device", result.getLatLong());
        } finally {
            assertTrue(file.delete());
        }
    }

    @Test(expected = IOException.class) public void unreadableInputFails() throws Exception {
        ImageUpload.encode(() -> new ByteArrayInputStream(new byte[]{1, 2, 3, 4}));
    }
}
