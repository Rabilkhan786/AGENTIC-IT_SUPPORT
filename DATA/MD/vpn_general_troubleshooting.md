---
document_id: KB-VPN-003
revision: 1
title: "VPN troubleshooting without an error code"
category: network
platform: "Any"
status: active
synthetic: true
---

# VPN troubleshooting without an error code

## Identify the symptom

If the employee only says the VPN is broken, ask for the exact error message or code. If the code is already known, ask for the operating system only when it changes the next step.

## Choose a guide

Use a current guide matching the confirmed platform and error. For a general failure, check whether normal internet access works. If the VPN connects but only one internal application fails, record that application as the affected service.

## When there is no error message

Choose the question that matches the last thing the employee saw. Ask only for information that is still missing.

| Report | Useful next question |
|---|---|
| "It spins forever." | Does ordinary browsing work before you try to connect? |
| "It keeps dropping." | Does it drop after sleep, when changing networks, or during active work? |
| "I am connected but cannot work." | Is one internal service unavailable or are several affected? |
| "I cannot sign in." | What exact non-sensitive message appears before the prompt returns? |

## Distinguish the client from the network

For an error tied to a specific client, record its name and operating system. AWS Client VPN, a managed Mac profile and the Windows built-in client may show different messages. Use a guide matching the actual client. If the product is unknown, keep it marked unknown.

## Follow up without repeating checks

A useful update is: "The VPN connects at home but drops when I switch networks. I have already reopened the client." Keep the previous results on the same ticket. Once the connection returns, test the original task before confirming recovery.

## Handoff

If the employee asks for a person, save the known facts and mark missing details as unknown. Do not repeat unsuccessful steps or ask for passwords.
