from fastapi import Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer
import jwt
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List

from app.core.config import settings
from app.core.database import get_db
from app.models.models import Usuario
from app.schemas.schemas import TokenData

# OAuth2PasswordBearer buscará el token en la cabecera Authorization
reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login",
    auto_error=False
)

def extract_token(request: Request, token_str: str = Depends(reusable_oauth2)) -> str:
    # Intentar obtener del header Authorization
    if token_str:
        return token_str
    
    # Intentar obtener de las cookies si es llamado desde el frontend de Express
    token_cookie = request.cookies.get("token")
    if token_cookie:
        return token_cookie
        
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Credenciales de autenticación no encontradas",
    )

async def get_current_user(
    db: AsyncSession = Depends(get_db),
    token: str = Depends(extract_token)
) -> Usuario:
    try:
        payload = jwt.decode(
            token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
        )
        email: str = payload.get("sub")
        if email is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token no válido: falta sujeto (sub)",
            )
        token_data = TokenData(
            email=email,
            rol=payload.get("rol"),
            usuario_id=payload.get("usuario_id"),
            comercio_id=payload.get("comercio_id"),
            sucursal_id=payload.get("sucursal_id")
        )
    except (jwt.PyJWTError, Exception):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token no válido o expirado",
        )
    
    query = select(Usuario).where(Usuario.id == token_data.usuario_id)
    result = await db.execute(query)
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado"
        )
    if user.estado != "Activo":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Usuario inactivo"
        )
    return user

class CheckRole:
    def __init__(self, allowed_roles: List[str]):
        self.allowed_roles = allowed_roles

    def __call__(self, current_user: Usuario = Depends(get_current_user)) -> Usuario:
        if current_user.rol not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permiso denegado. Se requiere uno de los siguientes roles: {', '.join(self.allowed_roles)}",
            )
        return current_user
