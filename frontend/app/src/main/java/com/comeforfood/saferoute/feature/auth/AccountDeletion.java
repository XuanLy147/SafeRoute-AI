package com.comeforfood.saferoute.feature.auth;

import android.content.Context;
import android.content.SharedPreferences;
import android.text.InputType;
import android.view.View;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.Toast;
import androidx.appcompat.app.AlertDialog;
import androidx.fragment.app.Fragment;
import com.comeforfood.saferoute.MainActivity;
import com.comeforfood.saferoute.R;
import com.comeforfood.saferoute.SafeRouteApp;
import com.comeforfood.saferoute.core.model.AuthDto;
import com.comeforfood.saferoute.core.network.ApiCalls;
import com.comeforfood.saferoute.core.session.SessionManager;
import com.comeforfood.saferoute.feature.report.ReportQueue;
import com.google.android.material.dialog.MaterialAlertDialogBuilder;
import com.google.gson.JsonObject;
import java.util.function.BiConsumer;
import retrofit2.Call;
import retrofit2.Callback;
import retrofit2.Response;

/** Says exactly what goes and what stays, then asks for the password. */
public final class AccountDeletion {
    private static final String EMAIL = "email";

    private AccountDeletion() {}

    public static void ask(Fragment screen) {
        Context context = screen.requireContext();
        EditText password = new EditText(context);
        password.setId(R.id.deletePassword);
        password.setHint(R.string.password_current_label);
        password.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        password.setTypeface(android.graphics.Typeface.DEFAULT); // The password type switches to a fixed-width font.
        password.setSaveEnabled(false);
        password.setMinHeight(Math.round(48 * context.getResources().getDisplayMetrics().density));
        FrameLayout frame = new FrameLayout(context);
        int side = Math.round(24 * context.getResources().getDisplayMetrics().density);
        frame.setPadding(side, 0, side, 0);
        frame.addView(password);
        AlertDialog dialog = new MaterialAlertDialogBuilder(context).setTitle(R.string.account_delete_question)
                .setMessage(R.string.account_delete_body).setView(frame)
                .setNegativeButton(R.string.account_delete_keep, null)
                .setPositiveButton(R.string.account_delete, null).create();
        dialog.setOnShowListener(d -> {
            View confirm = dialog.getButton(AlertDialog.BUTTON_POSITIVE);
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setTextColor(context.getColor(R.color.error));
            confirm.setOnClickListener(v -> {
                if (password.getText().length() == 0) { password.setError(context.getString(R.string.password_current_rule)); return; }
                confirm.setEnabled(false);
                SafeRouteApp app = (SafeRouteApp) screen.requireActivity().getApplication();
                send(app, password.getText().toString(), () -> {
                    if (dialog.isShowing()) dialog.dismiss();
                    Toast.makeText(app, R.string.account_deleted, Toast.LENGTH_LONG).show();
                    if (screen.isAdded()) ((MainActivity) screen.requireActivity()).logout();
                }, (code, message) -> {
                    if (!dialog.isShowing()) return;
                    confirm.setEnabled(true);
                    password.setError(code == 403 ? app.getString(R.string.password_wrong)
                            : code == 409 ? app.getString(R.string.account_delete_last_admin) : message);
                });
            });
        });
        dialog.show();
    }

    /** Not tied to the screen: rotating or leaving must not hide that the account is gone. */
    private static void send(SafeRouteApp app, String password, Runnable done, BiConsumer<Integer, String> refused) {
        SessionManager session = new SessionManager(app);
        String email = session.getEmail(), token = session.getToken();
        pending(app).edit().putString(EMAIL, email).apply();
        app.api().service.deleteAccount(new AuthDto.DeleteAccountRequest(password)).enqueue(new Callback<JsonObject>() {
            @Override public void onResponse(Call<JsonObject> call, Response<JsonObject> response) {
                if (response.isSuccessful()) {
                    ReportQueue.removeAll(app, email);
                    pending(app).edit().clear().apply();
                    done.run();
                    session.expireIfTokenMatches(token); // Also when the screen that asked is gone.
                    return;
                }
                if (response.errorBody() != null) response.errorBody().close();
                pending(app).edit().clear().apply();
                refused.accept(response.code(), ApiCalls.message(response.code()));
            }
            @Override public void onFailure(Call<JsonObject> call, Throwable error) {
                refused.accept(0, app.getString(R.string.account_delete_unknown)); // Settled by the next answer from the server.
            }
        });
    }

    /** The answer was lost: signed out by the server means deleted, a working session means not. */
    public static void settle(Context context, boolean signedIn) {
        String email = pending(context).getString(EMAIL, null);
        if (email == null) return;
        if (!signedIn) ReportQueue.removeAll(context, email);
        pending(context).edit().clear().apply();
    }

    private static SharedPreferences pending(Context context) {
        return context.getApplicationContext().getSharedPreferences("saferoute_account_deletion", Context.MODE_PRIVATE);
    }
}
