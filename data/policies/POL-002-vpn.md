# POL-002 · VPN and remote access
- Remote access uses the corporate VPN client "HaldenConnect" with MFA.
- VPN is mandatory for internal systems; SaaS tools with SSO do not require it.
- Common fix for "connected but no internal sites": disconnect, clear the DNS cache, reconnect.
- If the VPN certificate is expired (error code VPN-219), open a ticket in category "network": certificates are renewed by the network team within 1 business day.
- Personal devices may not connect to the VPN.
