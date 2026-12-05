#!/bin/zsh

# Script de ejemplo para envío de notificaciones
# Uso: notify.sh --message "Mensaje" --email usuario04@empresa.com

set -e

MESSAGE=""
EMAIL=""
WEBHOOK_URL=""

# Parsear argumentos
while [[ $# -gt 0 ]]; do
  case $1 in
    --message)
      MESSAGE="$2"
      shift 2
      ;;
    --email)
      EMAIL="$2"
      shift 2
      ;;
    --webhook)
      WEBHOOK_URL="$2"
      shift 2
      ;;
    -h|--help)
      echo "Uso: $0 --message <mensaje> [--email <correo>] [--webhook <url>]"
      exit 0
      ;;
    *)
      echo "Argumento desconocido: $1"
      exit 1
      ;;
  esac
done

if [ -z "$MESSAGE" ]; then
    echo "Error: --message es obligatorio"
    exit 1
fi

echo "📧 Enviando notificación..."
echo "📝 Mensaje: $MESSAGE"

# Notificación por webhook (Teams/Slack)
if [ ! -z "$WEBHOOK_URL" ]; then
    echo "🔗 Enviando a webhook..."
    curl -X POST "$WEBHOOK_URL" \
         -H "Content-Type: application/json" \
         -d "{\"text\": \"$MESSAGE\"}"
    echo "✅ Webhook enviado"
fi

# Simulación de envío por email
if [ ! -z "$EMAIL" ]; then
    echo "📧 Enviando email a: $EMAIL"
    # Aquí podrías usar sendmail, mail, o una API de correo
    echo "✅ Email simulado (implementar con tu servicio de correo)"
fi

echo "✅ Notificación completada"