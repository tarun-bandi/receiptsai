#!/bin/bash
# ReceiptsAI Demo Script
# Creates a payment -> webhook fires -> receipt created -> opens in browser
#
# Prerequisites:
#   1. docker compose up -d (postgres + redis)
#   2. uvicorn app.main:app --reload (backend)
#   3. ngrok http 8000
#   4. Square webhook URL set to {ngrok_url}/api/webhooks/square
#   5. OAuth completed: visit {ngrok_url}/merchants?provider=square -> Connect with Square

set -euo pipefail

BACKEND_URL="${BACKEND_URL:-http://localhost:8000}"

# --- Auto-detect ngrok URL ---
echo ""
echo "Detecting ngrok tunnel..."
NGROK_URL=$(curl -s localhost:4040/api/tunnels 2>/dev/null | \
  python3 -c "import sys,json; tunnels=json.loads(sys.stdin.read())['tunnels']; print(next(t['public_url'] for t in tunnels if t['public_url'].startswith('https')))" 2>/dev/null || true)

if [ -z "$NGROK_URL" ]; then
  echo "ERROR: Could not detect ngrok tunnel."
  echo "Make sure ngrok is running: ngrok http 8000"
  exit 1
fi
echo "  ngrok URL: ${NGROK_URL}"

# --- Verify backend is running ---
if ! curl -s "${BACKEND_URL}/docs" >/dev/null 2>&1; then
  echo "ERROR: Backend is not running at ${BACKEND_URL}"
  echo "Start it with: cd backend && uvicorn app.main:app --reload"
  exit 1
fi
echo "  Backend:   ${BACKEND_URL} ✓"

# --- Read merchant credentials from DB ---
SQUARE_TOKEN=$(psql -d receiptsai -t -A -c "SELECT provider_access_token FROM merchants WHERE provider='square' LIMIT 1;" 2>/dev/null | tr -d '[:space:]')
if [ -z "$SQUARE_TOKEN" ]; then
  echo ""
  echo "ERROR: No merchant found in database."
  echo "Complete OAuth first: open ${NGROK_URL}/merchants?provider=square in your browser"
  echo "  -> Click 'Connect with Square' and authorize the app."
  exit 1
fi
echo "  Merchant:  found ✓"

LOCATION_ID=$(psql -d receiptsai -t -A -c "SELECT provider_location_id FROM merchant_locations LIMIT 1;" 2>/dev/null | tr -d '[:space:]')
if [ -z "$LOCATION_ID" ]; then
  echo ""
  echo "ERROR: No location found in database."
  echo "This usually means OAuth succeeded but no locations were synced."
  exit 1
fi
echo "  Location:  ${LOCATION_ID} ✓"

# --- Create payment ---
AMOUNT=$(( (RANDOM % 7000) + 500 ))
AMOUNT_DISPLAY=$(printf '$%.2f' "$(echo "scale=2; $AMOUNT/100" | bc)")

echo ""
echo "================================================"
echo "  ReceiptsAI - Digital Receipt Demo"
echo "================================================"
echo ""
echo "Creating a ${AMOUNT_DISPLAY} payment on Square sandbox..."
echo ""

RESPONSE=$(curl -s -X POST https://connect.squareupsandbox.com/v2/payments \
  -H "Authorization: Bearer ${SQUARE_TOKEN}" \
  -H "Content-Type: application/json" \
  -d "{
    \"idempotency_key\": \"$(uuidgen)\",
    \"source_id\": \"cnon:card-nonce-ok\",
    \"amount_money\": { \"amount\": ${AMOUNT}, \"currency\": \"USD\" },
    \"location_id\": \"${LOCATION_ID}\"
  }")

PAYMENT_ID=$(echo "$RESPONSE" | python3 -c "import sys,json; print(json.loads(sys.stdin.read())['payment']['id'])" 2>/dev/null)

if [ -z "$PAYMENT_ID" ]; then
  echo "Failed to create payment!"
  echo "$RESPONSE" | python3 -m json.tool 2>/dev/null || echo "$RESPONSE"
  exit 1
fi

echo "Payment created: ${PAYMENT_ID}"
echo "Amount: ${AMOUNT_DISPLAY}"
echo ""
echo "Waiting for Square webhook to fire..."

# --- Poll for receipt ---
RECEIPT_TOKEN=""
for i in {1..20}; do
  sleep 1
  printf "."

  RECEIPT_TOKEN=$(curl -s "${BACKEND_URL}/api/receipts/payment/square/${PAYMENT_ID}" 2>/dev/null | \
    python3 -c "import sys,json; print(json.loads(sys.stdin.read()).get('token',''))" 2>/dev/null || true)

  if [ -n "$RECEIPT_TOKEN" ] && [ "$RECEIPT_TOKEN" != "" ]; then
    break
  fi
done

echo ""
echo ""

if [ -z "$RECEIPT_TOKEN" ] || [ "$RECEIPT_TOKEN" = "" ]; then
  echo "Webhook hasn't arrived yet after 20s. Check backend logs."
  echo "Manual check: ${BACKEND_URL}/api/receipts/payment/square/${PAYMENT_ID}"
  exit 1
fi

RECEIPT_URL="${NGROK_URL}/r/${RECEIPT_TOKEN}"

echo "Receipt created!"
echo ""
echo "Receipt URL: ${RECEIPT_URL}"
echo ""
echo "Opening in browser..."
sleep 1
open "$RECEIPT_URL"

echo ""
echo "================================================"
echo "  Demo complete!"
echo "  Payment: ${AMOUNT_DISPLAY} -> Webhook -> Receipt -> Web"
echo "================================================"
echo ""
