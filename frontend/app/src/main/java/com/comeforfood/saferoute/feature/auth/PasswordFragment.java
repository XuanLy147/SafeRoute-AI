package com.comeforfood.saferoute.feature.auth;

import android.os.Bundle;
import android.util.Patterns;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.view.inputmethod.EditorInfo;
import android.widget.EditText;
import android.widget.Toast;
import androidx.annotation.NonNull;
import androidx.fragment.app.Fragment;
import androidx.lifecycle.ViewModelProvider;
import com.comeforfood.saferoute.MainActivity;
import com.comeforfood.saferoute.R;
import com.comeforfood.saferoute.databinding.FragmentPasswordBinding;
import java.nio.charset.StandardCharsets;

/** Change the password while signed in, or set a new one with a code from an administrator. */
public class PasswordFragment extends Fragment {
    public static final int MIN_LENGTH = 8;
    private static final String RESET = "reset", EMAIL = "email";
    private FragmentPasswordBinding binding;
    private AuthViewModel model;

    public static PasswordFragment change() { return at(false, ""); }
    public static PasswordFragment reset(String email) { return at(true, email); }
    private static PasswordFragment at(boolean reset, String email) {
        PasswordFragment f = new PasswordFragment();
        Bundle args = new Bundle();
        args.putBoolean(RESET, reset);
        args.putString(EMAIL, email);
        f.setArguments(args);
        return f;
    }

    private boolean resetting() { return requireArguments().getBoolean(RESET); }

    @Override public View onCreateView(@NonNull LayoutInflater inflater, ViewGroup parent, Bundle saved) {
        binding = FragmentPasswordBinding.inflate(inflater, parent, false);
        return binding.getRoot();
    }

    @Override public void onViewCreated(@NonNull View view, Bundle saved) {
        model = new ViewModelProvider(this).get(AuthViewModel.class);
        boolean reset = resetting();
        binding.passwordTitle.setText(reset ? R.string.password_reset_title : R.string.password_change_title);
        binding.passwordSubtitle.setText(reset ? R.string.password_reset_subtitle : R.string.password_change_subtitle);
        binding.resetFields.setVisibility(reset ? View.VISIBLE : View.GONE);
        binding.changeFields.setVisibility(reset ? View.GONE : View.VISIBLE);
        if (saved == null) binding.resetEmail.setText(requireArguments().getString(EMAIL, ""));
        binding.passwordBack.setOnClickListener(v -> host().navigateBack());
        binding.passwordSubmit.setOnClickListener(v -> submit());
        binding.passwordConfirm.setOnEditorActionListener((v, id, event) -> {
            if (id != EditorInfo.IME_ACTION_DONE) return false;
            submit();
            return true;
        });
        model.state.observe(getViewLifecycleOwner(), s -> {
            binding.passwordSubmit.setEnabled(!s.loading);
            binding.passwordSubmit.setText(s.loading ? R.string.password_saving : R.string.password_save);
            binding.passwordBack.setEnabled(!s.loading);
            binding.passwordMessage.setText(s.message);
            binding.passwordMessage.setVisibility(s.message.isEmpty() ? View.GONE : View.VISIBLE);
            if (!s.complete) return;
            model.consumeSuccess();
            for (EditText field : new EditText[]{binding.passwordCurrent, binding.passwordNew, binding.passwordConfirm}) field.setText("");
            Toast.makeText(requireContext(), R.string.password_saved, Toast.LENGTH_LONG).show();
            if (reset) host().openSessionHome();
            else host().navigateBack();
        });
    }

    private void submit() {
        if (model.state.getValue().loading) return;
        String email = binding.resetEmail.getText().toString().trim();
        String code = binding.resetCode.getText().toString().trim();
        String current = binding.passwordCurrent.getText().toString();
        String replacement = binding.passwordNew.getText().toString();
        if (resetting()) {
            if (!Patterns.EMAIL_ADDRESS.matcher(email).matches()) { error(binding.resetEmail, R.string.err_invalid_email); return; }
            if (code.length() < 10) { error(binding.resetCode, R.string.password_code_rule); return; }
        } else if (current.isEmpty()) { error(binding.passwordCurrent, R.string.password_current_rule); return; }
        if (replacement.codePointCount(0, replacement.length()) < MIN_LENGTH
                || replacement.getBytes(StandardCharsets.UTF_8).length > 72) { error(binding.passwordNew, R.string.password_rule); return; }
        if (!replacement.equals(binding.passwordConfirm.getText().toString())) {
            error(binding.passwordConfirm, R.string.err_password_mismatch);
            return;
        }
        if (resetting()) model.resetPassword(email, code, replacement);
        else model.changePassword(current, replacement);
    }

    private void error(EditText field, int message) { field.setError(getString(message)); field.requestFocus(); }
    private MainActivity host() { return (MainActivity) requireActivity(); }
    @Override public void onDestroyView() { binding = null; super.onDestroyView(); }
}
