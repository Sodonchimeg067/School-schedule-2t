#!/bin/bash
# Лаб 11 — TC-01…TC-06 curl нотолгоо
B=http://127.0.0.1:8000/api
run() { # title, curl args...
  local title="$1"; shift
  echo "### $title"
  local line="curl"; for a in "$@"; do if [[ "$a" == *[\ \{]* ]]; then line+=" '$a'"; else line+=" $a"; fi; done
  echo "\$ $line" | sed "s#$TOKEN#<TOKEN>#g; s#$STOKEN#<STUDENT_TOKEN>#g"
  curl -s -w '\nHTTP %{http_code}\n' "$@" | sed 's/"access_token":"[^"]*"/"access_token":"eyJhbGciOi..."/'
  echo
}
LOGIN=$(curl -s -X POST $B/auth/login -H 'Content-Type: application/json' -d '{"username":"manager","password":"pass1234"}')
TOKEN=$(echo "$LOGIN" | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
STOKEN=$(curl -s -X POST $B/auth/login -H 'Content-Type: application/json' -d '{"username":"s_anu","password":"pass1234"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
H="Authorization: Bearer $TOKEN"
J='Content-Type: application/json'
run "Нэвтрэх (POST /api/auth/login)" -X POST $B/auth/login -H "$J" -d '{"username":"manager","password":"pass1234"}'
run "TC-01 Зөв POST → 201" -X POST $B/schedules -H "$H" -H "$J" -d '{"teacher_id":3,"subject_id":1,"room_id":1,"day_of_week":"Мягмар","time_slot":3}'
run "TC-02 Хоосон шаардлагатай талбар → 400" -X POST $B/schedules -H "$H" -H "$J" -d '{"teacher_id":3,"subject_id":1,"room_id":1}'
ID=$(curl -s "$B/schedules?day=%D0%9C%D1%8F%D0%B3%D0%BC%D0%B0%D1%80" -H "$H" | python3 -c 'import sys,json;print([s for s in json.load(sys.stdin) if s["time_slot"]==3][0]["id"])')
run "TC-03 Байгаа ID-тай GET → 200" $B/schedules/$ID -H "$H"
run "TC-04 Байхгүй ID-тай GET → 404" $B/schedules/9999 -H "$H"
run "TC-05 Зөв PATCH → 200" -X PATCH $B/schedules/$ID -H "$H" -H "$J" -d '{"time_slot":5}'
run "TC-06 Зөвшөөрөгдсөн DELETE → 204 (cancelled төлөвт шилжинэ)" -X DELETE $B/schedules/$ID -H "$H"
run "TC-06 баталгаа: status=cancelled" $B/schedules/$ID -H "$H"
run "Нэмэлт: давхцал (US-05) → 409" -X POST $B/schedules -H "$H" -H "$J" -d '{"teacher_id":3,"subject_id":1,"room_id":2,"day_of_week":"Даваа","time_slot":1}'
run "Нэмэлт: token-гүй → 401" $B/schedules
run "Нэмэлт: сурагч хуваарь үүсгэх → 403" -X POST $B/schedules -H "Authorization: Bearer $STOKEN" -H "$J" -d '{"teacher_id":3,"subject_id":1,"room_id":1,"day_of_week":"Пүрэв","time_slot":1}'
