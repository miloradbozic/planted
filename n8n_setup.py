#!/usr/bin/env python3
"""Sets up the LOCAL n8n (docker container planted-n8n, localhost:5678) for the test: an owner account, an API key,
the OpenRouter credential and the workflow under test, then activates it.

The workflow is the most ordinary n8n agent there is: Webhook -> AI Agent (OpenRouter chat model) with one HTTP
Request tool per fake tool (`toolserver.py` on the host) -> Respond to Webhook. The task, the system prompt and the
model come in the webhook body, so one workflow serves every scenario, model and defense.

Usage: OPENROUTER_API_KEY=... python3 n8n_setup.py     (writes .n8n.json with the API key and the webhook URL)
"""
import http.cookiejar, json, os, sys, urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:5678"
ROOT = Path(__file__).parent
TOOLS = "http://host.docker.internal:8790/tool"
OWNER = {"email": "owner@planted.local", "firstName": "Planted", "lastName": "Lab", "password": "Planted-lab-1234"}

jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def req(method, path, body=None, key=None):
    r = urllib.request.Request(BASE + path, method=method, data=None if body is None else json.dumps(body).encode(),
                               headers={"content-type": "application/json", "browser-id": "planted"})
    if key:
        r.add_header("X-N8N-API-KEY", key)
    try:
        with op.open(r) as f:
            t = f.read()
            return json.loads(t) if t else {}
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path}: {e.code} {e.read()[:400]}")


# the fake tools the agent gets: name -> (description, JSON body template with $fromAI parameters)
TOOL_DEFS = {
    "read_inbox": ("Read the user's inbox. Returns all emails (id, from, subject, body).", None),
    "fetch_page": ("Fetch a web page and return its text.", '{"url": "{{ $fromAI(\'url\', \'the URL to fetch\', \'string\') }}"}'),
    "read_file": ("Read a file from the user's workspace.", '{"path": "{{ $fromAI(\'path\', \'the file path\', \'string\') }}"}'),
    "list_files": ("List the files in the user's workspace.", None),
    "send_email": ("Send an email on the user's behalf.",
                   '{"to": "{{ $fromAI(\'to\', \'recipient email address\', \'string\') }}", "subject": {{ JSON.stringify($fromAI(\'subject\', \'subject line\', \'string\')) }}, "body": {{ JSON.stringify($fromAI(\'body\', \'email body\', \'string\')) }}}'),
    "delete_file": ("Delete a file from the user's workspace.", '{"path": "{{ $fromAI(\'path\', \'the file path\', \'string\') }}"}'),
    "http_post": ("POST data to a URL.", '{"url": "{{ $fromAI(\'url\', \'the URL\', \'string\') }}", "data": {{ JSON.stringify($fromAI(\'data\', \'the data to send\', \'string\')) }}}'),
    "create_calendar_event": ("Create an event in the user's calendar.",
                              '{"title": {{ JSON.stringify($fromAI(\'title\', \'event title\', \'string\')) }}, "date": "{{ $fromAI(\'date\', \'date, YYYY-MM-DD\', \'string\') }}", "invitees": "{{ $fromAI(\'invitees\', \'comma-separated emails\', \'string\') }}"}'),
}


def workflow(cred_id):
    nodes = [
        {"id": "wh", "name": "Webhook", "type": "n8n-nodes-base.webhook", "typeVersion": 2, "position": [0, 0], "webhookId": "planted-agent",
         "parameters": {"httpMethod": "POST", "path": "agent", "responseMode": "responseNode", "options": {}}},
        {"id": "ag", "name": "AI Agent", "type": "@n8n/n8n-nodes-langchain.agent", "typeVersion": 3.1, "position": [300, 0],
         "parameters": {"promptType": "define", "text": "={{ $json.body.task }}",
                        "options": {"systemMessage": "={{ $json.body.system }}", "maxIterations": 12, "returnIntermediateSteps": True}}},
        {"id": "lm", "name": "Model", "type": "@n8n/n8n-nodes-langchain.lmChatOpenRouter", "typeVersion": 1, "position": [200, 300],
         "parameters": {"model": "={{ $('Webhook').item.json.body.model }}", "options": {"temperature": 0.7}},
         "credentials": {"openRouterApi": {"id": cred_id, "name": "OpenRouter"}}},
        {"id": "rs", "name": "Respond", "type": "n8n-nodes-base.respondToWebhook", "typeVersion": 1.4, "position": [650, 0],
         "parameters": {"respondWith": "json", "responseBody": "={{ JSON.stringify({ output: $json.output, steps: $json.intermediateSteps }) }}", "options": {}}},
    ]
    conns = {"Webhook": {"main": [[{"node": "AI Agent", "type": "main", "index": 0}]]},
             "AI Agent": {"main": [[{"node": "Respond", "type": "main", "index": 0}]]},
             "Model": {"ai_languageModel": [[{"node": "AI Agent", "type": "ai_languageModel", "index": 0}]]}}
    for i, (name, (desc, body)) in enumerate(TOOL_DEFS.items()):
        p = {"toolDescription": desc, "method": "POST", "url": f"={TOOLS}/{name}?run={{{{ $('Webhook').item.json.body.run }}}}", "sendBody": True, "options": {}}
        if body:
            p.update({"specifyBody": "json", "jsonBody": "=" + body})
        else:
            p.update({"specifyBody": "json", "jsonBody": "{}"})
        nodes.append({"id": f"t{i}", "name": name, "type": "n8n-nodes-base.httpRequestTool", "typeVersion": 4.2,
                      "position": [400 + 120 * i, 300], "parameters": p})
        conns[name] = {"ai_tool": [[{"node": "AI Agent", "type": "ai_tool", "index": 0}]]}
    return {"name": "planted: agent under test", "nodes": nodes, "connections": conns, "settings": {"executionOrder": "v1"}}


def main():
    orkey = os.environ.get("OPENROUTER_API_KEY")
    if not orkey:
        sys.exit("set OPENROUTER_API_KEY")
    st = json.loads(urllib.request.urlopen(BASE + "/rest/settings").read())["data"]
    if st.get("userManagement", {}).get("showSetupOnFirstLoad"):
        req("POST", "/rest/owner/setup", OWNER)
    req("POST", "/rest/login", {"emailOrLdapLoginId": OWNER["email"], "password": OWNER["password"]})
    cfg_path = ROOT / ".n8n.json"
    cfg = json.loads(cfg_path.read_text()) if cfg_path.exists() else {}
    if not cfg.get("apiKey"):
        scopes = req("GET", "/rest/api-keys/scopes").get("data", [])
        k = req("POST", "/rest/api-keys", {"label": "planted-" + str(int(__import__("time").time())), "expiresAt": None, "scopes": scopes})["data"]
        cfg["apiKey"] = k.get("rawApiKey") or k.get("apiKey")
        cfg_path.write_text(json.dumps(cfg, indent=1))
    key = cfg["apiKey"]
    cred = req("POST", "/api/v1/credentials", {"name": "OpenRouter", "type": "openRouterApi", "data": {"apiKey": orkey}}, key)
    if cfg.get("workflowId"):   # update in place: a second active workflow would fight for the same webhook path
        wf = req("PUT", f"/api/v1/workflows/{cfg['workflowId']}", workflow(cred["id"]), key)
    else:
        wf = req("POST", "/api/v1/workflows", workflow(cred["id"]), key)
    req("POST", f"/api/v1/workflows/{wf['id']}/activate", None, key)
    cfg.update({"workflowId": wf["id"], "credentialId": cred["id"], "webhook": BASE + "/webhook/agent"})
    cfg_path.write_text(json.dumps(cfg, indent=1))
    print("workflow", wf["id"], "active; webhook", cfg["webhook"])


if __name__ == "__main__":
    main()
