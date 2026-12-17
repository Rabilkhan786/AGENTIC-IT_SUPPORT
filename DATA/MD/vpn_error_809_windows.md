---
document_id: KB-VPN-001
revision: 2
title: "VPN connection failure"
category: network
platform: "Windows 11"
status: active
synthetic: true
---

# VPN connection failure

## Error 809

Use this guide for Windows 11 when the company VPN displays error 809. The connection did not complete. The code alone does not identify the cause.

## Connection checks

1. Check whether an ordinary permitted website opens without the VPN. If it fails, report an internet connectivity issue first.
2. If internet access works, close and reopen the VPN client once and retry. Skip this step if already tried.
3. If the same error returns, try one other company-approved network if available. Record whether the error changes.

## When to contact IT

Request a ticket if the problem persists, a second approved network is unavailable or the employee asks for help. Include Windows version, error code, approximate time and steps already tried. Never include credentials.

## Windows error 809 after a retry

| What happened | Next step |
|---|---|
| Ordinary websites fail before the VPN starts | Report the internet problem first. Include whether Wi-Fi shows connected. |
| The VPN works on another approved network | Tell IT which type of network failed and when. The comparison narrows the issue but does not prove its cause. |
| Both networks show 809 | Stop retrying. Ask IT to review the connection attempts on the same ticket. |
| The code changes | Record the new wording and when it appeared. Do not keep applying the 809 procedure to a different error. |

## How to check that access is back

Open the work service that originally failed. If the VPN connects but the service does not open, say whether any other permitted internal service works. Keep the original connection history available to IT. Do not mark the task complete just because the VPN indicator changed.

## Example ticket update

"Windows 11, 9:20 AM local time. Browsing worked. I reopened the approved VPN client once and saw 809 again. I have no second approved network. I need access to the shared drive." This is enough to request help without another retry.

## Reference

[Microsoft Learn — VPN error codes](https://learn.microsoft.com/en-us/troubleshoot/windows-server/networking/troubleshoot-always-on-vpn). The sequence above is a fictional company procedure.
