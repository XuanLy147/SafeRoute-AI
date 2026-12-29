package com.comeforfood.saferoute.feature.auth;

import android.content.Context;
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

/** Says exactly what goes and what stays, then asks for the password. */
public final class AccountDeletion {
    private AccountDeletion() {}

    public static void ask(Fragment screen) {
        Context context = screen.requireContext();
        EditText password = new EditText(context);
        password.setId(R.id.deletePassword);
        password.setHint(R.string.password_current_label);
        password.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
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
                MainActivity host = (MainActivity) screen.requireActivity();
                String email = new SessionManager(context).getEmail();
                ApiCalls.enqueueDetailed(screen.getViewLifecycleOwner(),
                        app.api().service.deleteAccount(new AuthDto.DeleteAccountRequest(password.getText().toString())), done -> {
                    dialog.dismiss();
                    ReportQueue.removeAll(app, email);
                    Toast.makeText(app, R.string.account_deleted, Toast.LENGTH_LONG).show();
                    host.logout();
                }, (code, message) -> {
                    confirm.setEnabled(true);
                    password.setError(code == 403 ? context.getString(R.string.password_wrong)
                            : code == 409 ? context.getString(R.string.account_delete_last_admin) : message);
                });
            });
        });
        dialog.show();
    }
}
