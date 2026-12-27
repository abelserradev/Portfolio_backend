from pydantic import BaseModel, EmailStr, Field, field_validator


class ContactSubmitRequest(BaseModel):
    # Los límites se aplican después del recorte: un espacio final no debe tumbar un campo válido
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    subject: str = Field(min_length=1, max_length=160)
    message: str = Field(min_length=1, max_length=4000)

    @field_validator("name", "subject", mode="before")
    @classmethod
    def recortar_linea_simple(cls, valor: object) -> object:
        if not isinstance(valor, str):
            return valor
        # Un salto de línea en asunto o nombre puede colarse en cabeceras del correo
        if any(ch in valor for ch in ("\x00", "\r", "\n")):
            raise ValueError("texto inválido")
        return valor.strip()

    @field_validator("message", mode="before")
    @classmethod
    def recortar_mensaje(cls, valor: object) -> object:
        if not isinstance(valor, str):
            return valor
        if "\x00" in valor:
            raise ValueError("texto inválido")
        return valor.strip()


class ContactSubmitResponse(BaseModel):
    ok: bool
