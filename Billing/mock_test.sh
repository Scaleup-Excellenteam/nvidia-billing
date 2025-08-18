#!/bin/bash
set -euo pipefail

BASE="http://localhost:8080"

echo "== Health check =="
curl -s $BASE/health | jq .

echo "== 1) Start container pod-x =="
curl -s -X POST $BASE/event/container_started \
  -H "content-type: application/json" \
  -d '{"container_id":"pod-x","customer_id":"cust_demo","image":"org/web:1.0","limits":{"vcpu":1,"mem_gb":1.0}}' | jq .

sleep 2

echo "== 2) Record resource violation =="
curl -s -X POST $BASE/event/resource_violation \
  -H "content-type: application/json" \
  -d '{"container_id":"pod-x","metric":"mem_gb","value":1.5,"limit":1.0}' | jq .

sleep 2

echo "== 3) Destroy container pod-x =="
curl -s -X POST $BASE/event/container_destroyed \
  -H "content-type: application/json" \
  -d '{"container_id":"pod-x","reason":"scale_down"}' | jq .

FROM=$(date -u -d "30 minutes ago" +"%Y-%m-%dT%H:%M:%SZ")
TO=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

echo "== 4) Invoice for cust_demo =="
curl -s "$BASE/billing/invoice/cust_demo?date_from=$FROM&date_to=$TO" | jq .

echo "== 5) DB peek (containers) =="
curl -s "$BASE/db/fetch?table=containers" | jq .

echo "== 5) DB peek (events) =="
curl -s "$BASE/db/fetch?table=events" | jq .

echo "== 5) DB peek (violations) =="
curl -s "$BASE/db/fetch?table=violations" | jq .

echo "== DONE ✅ =="
