import os

# Randevu en geç başlangıcından bu kadar saat önce iptal edilebilir (sözleşme madde 7).
CANCEL_WINDOW_HOURS = 48
OPENING_HOUR, CLOSING_HOUR = 9, 18
WEBHOOK_SECRET = os.environ["CLINIC_WEBHOOK_SECRET"]  # zorunlu: yoksa uygulama açılmaz
