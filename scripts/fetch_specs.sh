#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
X="$ROOT/specs/extra"
mkdir -p "$X/stripe" "$X/github" "$X/slack" "$X/twilio"
curl -fsSL https://raw.githubusercontent.com/stripe/openapi/master/openapi/spec3.json -o "$X/stripe/spec3.json"
curl -fsSL https://raw.githubusercontent.com/github/rest-api-description/main/descriptions/api.github.com/api.github.com.json -o "$X/github/api.github.com.json"
curl -fsSL https://raw.githubusercontent.com/slackapi/slack-api-specs/master/web-api/slack_web_openapi_v2.json -o "$X/slack/slack_web_openapi_v2.json"
TMP="$(mktemp -d)"
git clone -q --depth 1 https://github.com/twilio/twilio-oai "$TMP/twilio"
cp "$TMP"/twilio/spec/json/*.json "$X/twilio/"
rm -rf "$TMP"
echo "specs ready in $X"
ls "$X"/*
