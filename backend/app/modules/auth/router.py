from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.core.rate_limit import login_limit, password_limit, register_limit
from app.core.security import (
    burn_password_check,
    create_access_token,
    get_current_user,
    get_password_hash,
    verify_password,
)
from app.db.session import get_db
from app.models.entities import User, UserRole
from app.modules.auth.account import delete_account, reset_code_matches, set_password
from app.modules.auth.schemas import (
    AccountDeleted,
    ChangePasswordRequest,
    DeleteAccountRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserProfileResponse,
)

router = APIRouter(responses=error_responses(400, 401, 403, 409, 503))


def session_for(user: User) -> TokenResponse:
    token = create_access_token(
        {"sub": str(user.id), "email": user.email, "role": user.role.value, "ver": user.token_version}
    )
    return TokenResponse(
        access_token=token, token_type="bearer", role=user.role, user_id=user.id, email=user.email,
        full_name=user.full_name,
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Đăng nhập hệ thống",
    description="Xác thực email và mật khẩu, cấp phát JWT Bearer Token chứa thông tin vai trò (USER, REVIEWER, ADMIN).",
)
def login(request: LoginRequest, db: Session = Depends(get_db), _: None = Depends(login_limit)):
    # One message and the same bcrypt cost for every failure, so the response does not
    # reveal whether an email is registered.
    failure = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Email hoặc mật khẩu không chính xác.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if len(request.password.encode("utf-8")) > 72:
        raise failure
    user = db.query(User).filter(User.email == request.email).first()
    if user is None:
        burn_password_check(request.password)
        raise failure
    if not verify_password(request.password, user.password_hash):
        raise failure
    return session_for(user)


@router.post(
    "/register",
    response_model=TokenResponse,
    summary="Đăng ký tài khoản",
    description="Tạo tài khoản mới với vai trò mặc định là USER.",
)
def register(request: RegisterRequest, db: Session = Depends(get_db), _: None = Depends(register_limit)):
    # Chỉ cho phép đăng ký vai trò USER qua public endpoint
    if request.role and request.role != UserRole.USER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Không thể tự cấp quyền REVIEWER hoặc ADMIN qua đăng ký thông thường.",
        )

    if len(request.password.encode("utf-8")) > 72:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mật khẩu quá dài (vượt quá 72 bytes theo giới hạn bảo mật chuẩn Bcrypt).",
        )

    user = db.query(User).filter(User.email == request.email).first()
    if user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email này đã được đăng ký trong hệ thống.",
        )

    new_user = User(
        email=request.email,
        full_name=request.full_name,
        password_hash=get_password_hash(request.password),
        role=UserRole.USER,
        created_at=datetime.now(UTC),
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return session_for(new_user)


@router.get(
    "/me",
    response_model=UserProfileResponse,
    summary="Thông tin tài khoản hiện tại",
    description="Lấy thông tin cá nhân của người dùng đã xác thực bằng JWT Bearer Token.",
)
def get_me(current_user: User = Depends(get_current_user)):
    return UserProfileResponse(
        id=current_user.id,
        full_name=current_user.full_name,
        email=current_user.email,
        role=current_user.role,
        created_at=current_user.created_at or datetime.now(UTC),
    )


@router.post(
    "/change-password",
    response_model=TokenResponse,
    summary="Đổi mật khẩu",
    description="Trả về phiên mới. Mọi phiên đăng nhập trước đó (kể cả máy khác) hết hiệu lực.",
)
def change_password(
    request: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(password_limit),
):
    if not verify_password(request.current_password, current_user.password_hash):
        raise HTTPException(403, "Mật khẩu hiện tại không chính xác.")
    if request.new_password == request.current_password:
        raise HTTPException(400, "Mật khẩu mới phải khác mật khẩu hiện tại.")
    set_password(current_user, request.new_password)
    db.commit()
    return session_for(current_user)


@router.post(
    "/reset-password",
    response_model=TokenResponse,
    summary="Đặt lại mật khẩu bằng mã",
    description="Mã một lần do quản trị viên cấp, hiệu lực 30 phút. Sai mã hay sai email đều nhận cùng một lỗi.",
)
def reset_password(
    request: ResetPasswordRequest, db: Session = Depends(get_db), _: None = Depends(password_limit)
):
    user = db.query(User).filter(User.email == request.email).with_for_update().first()
    if not reset_code_matches(user, request.code):
        raise HTTPException(400, "Email hoặc mã không đúng, hoặc mã đã hết hạn.")
    set_password(user, request.new_password)
    db.commit()
    return session_for(user)


@router.post(
    "/delete-account",
    status_code=status.HTTP_200_OK,
    response_model=AccountDeleted,
    summary="Xóa tài khoản",
    description=(
        "Xóa email, tên, bình chọn, thông báo, các báo cáo chưa duyệt hoặc bị từ chối và ảnh của chúng. "
        "Báo cáo đã xác minh ở lại bản đồ, không còn mô tả và không gắn với người gửi."
    ),
)
def remove_account(
    request: DeleteAccountRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(password_limit),
):
    delete_account(db, current_user, request.password)
    return AccountDeleted()
