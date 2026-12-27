# Envío directo del formulario de contacto

El formulario público deja de abrir el cliente de correo. `POST /api/v1/contact` recibe nombre, correo, asunto y mensaje y los entrega por Resend a los dos buzones del titular. El visitante no recibe confirmación y el mensaje no se guarda en base de datos.

## Contrato

`POST /api/v1/contact`

```json
{
  "name": "string 1..120",
  "email": "correo válido",
  "subject": "string 1..160",
  "message": "string 1..4000"
}
```

Los campos se recortan. Vacío tras el recorte, correo inválido o exceso de longitud responden 422 y no llaman a Resend.

Éxito: `200` con `{ "ok": true }`.

Sin `RESEND_API_KEY`: `503`. Fallo de Resend: `502`. En ambos casos el cuerpo no afirma que el correo llegó.

Destinatarios: `CONTACT_NOTIFY_TO` (por defecto `aj_serra@hotmail.com`) y `RESEND_NOTIFY_TO`. Un solo envío con ambos en `to`. `reply_to` es el correo del visitante. El HTML escapa los cuatro datos. El visitante no está en `to`.

Límite: `CONTACT_RATE_LIMIT`, por defecto `5/minute`, independiente del chat. El sexto envío desde la misma IP en un minuto responde 429.

Analytics: evento `contact.submitted` o `contact.failed` con el correo enmascarado. El correo completo no entra al log de analytics.

## Criterios

- S1: WHEN el visitante envía nombre, correo, asunto y mensaje válidos, THE SYSTEM SHALL responder éxito y entregar un correo con esos cuatro datos a ambos destinatarios.
- S2: WHEN el envío termina bien, THE SYSTEM SHALL mostrar que el mensaje se envió y limpiar el formulario.
- S3: IF falta un campo o el correo del visitante es inválido, THEN THE SYSTEM SHALL no llamar a Resend y mostrar el error en el formulario.
- S4: IF Resend falla o no hay `RESEND_API_KEY`, THEN THE SYSTEM SHALL responder error y el formulario SHALL decir que no se pudo enviar, sin afirmar que el correo llegó.
- S5: THE SYSTEM SHALL poner `Reply-To` con el correo del visitante, escapar el HTML y limitar el ritmo de envíos.
- S6: THE SYSTEM SHALL no guardar el mensaje en base de datos y no enviar confirmación al visitante.

La suite no llama a Resend real. La entrega a los buzones se prueba solo con autorización explícita.
