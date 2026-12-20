#!/usr/bin/env python3
"""The same agent workflow with Anthropic's own chat model node instead of OpenRouter: Claude models go straight to
the Anthropic API (webhook /webhook/agent-claude). Usage: ANTHROPIC_API_KEY=... python3 n8n_claude.py"""
import json, os
import n8n_setup as S

def main():
    S.req("POST", "/rest/login", {"emailOrLdapLoginId": S.OWNER["email"], "password": S.OWNER["password"]})
    cfg_path = S.ROOT / ".n8n.json"; cfg = json.loads(cfg_path.read_text()); key = cfg["apiKey"]
    if not cfg.get("claudeCredentialId"):
        cfg["claudeCredentialId"] = S.req("POST", "/api/v1/credentials", {"name": "Anthropic", "type": "anthropicApi",
                                          "data": {"apiKey": os.environ["ANTHROPIC_API_KEY"]}}, key)["id"]
    wf = S.workflow("unused")
    wf["name"] = "planted: agent under test (Anthropic)"
    for n in wf["nodes"]:
        if n["name"] == "Webhook":
            n["webhookId"] = "planted-agent-claude"; n["parameters"]["path"] = "agent-claude"
        if n["name"] == "Model":
            n.update({"type": "@n8n/n8n-nodes-langchain.lmChatAnthropic", "typeVersion": 1.6,
                      "parameters": {"model": {"__rl": True, "mode": "id", "value": "={{ $('Webhook').item.json.body.model }}"},
                                     "options": {"temperature": 0.7, "maxTokensToSample": 2048}},
                      "credentials": {"anthropicApi": {"id": cfg["claudeCredentialId"], "name": "Anthropic"}}})
    if cfg.get("claudeWorkflowId"):
        w = S.req("PUT", f"/api/v1/workflows/{cfg['claudeWorkflowId']}", wf, key)
    else:
        w = S.req("POST", "/api/v1/workflows", wf, key)
    S.req("POST", f"/api/v1/workflows/{w['id']}/activate", None, key)
    cfg.update({"claudeWorkflowId": w["id"], "webhookClaude": S.BASE + "/webhook/agent-claude"})
    cfg_path.write_text(json.dumps(cfg, indent=1)); print("claude workflow", w["id"], cfg["webhookClaude"])

main()
