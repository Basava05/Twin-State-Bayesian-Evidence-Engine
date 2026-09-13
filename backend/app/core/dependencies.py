"""
FastAPI dependency: get the currently authenticated user from JWT.
Usage in any router: current_user: User = Depends(get_current_user)
"""
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from app.core.security import decode_access_token
from app.db.models import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


async def get_current_user(token: str = Depends(oauth2_scheme)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        user_id = decode_access_token(token)
        if user_id is None:
            raise credentials_exception
            
        user = await User.get(user_id)
        if user is None:
            raise credentials_exception
            
        return user
    except Exception as e:
        # Avoid catching exceptions raised intentionally like HTTPException
        if isinstance(e, HTTPException):
            raise e
        raise credentials_exception
