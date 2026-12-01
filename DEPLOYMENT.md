# Deployment notes

Run the crawler manually first from a machine with access to oddlysane.org. Validate several extracted records against the live product pages before scheduling anything.

Target schedule after validation: 08:00 daily, timezone `Asia/Kolkata`. In n8n, use a Schedule Trigger with this timezone and invoke the Python job on a persistent host.

Gmail delivery requires the owner's explicit OAuth authorization. Do not store Gmail passwords, OAuth tokens, cookies, or API keys in this repository.

The daily workflow should email a draft campaign and asset for review. Facebook posting remains manual. No automation is active until the workflow is configured and tested.


## Gmail review delivery

The optional `email_delivery.py` command is dry-run by default. Configure a local Google OAuth Desktop app client and `CAMPAIGN_EMAIL_TO`, preview with `python email_delivery.py`, then explicitly send once with `python email_delivery.py --send`. The OAuth client file and token are local-only and git-ignored. Use the minimum Gmail send scope. Do not add the email command to Task Scheduler until the first manual send has been tested and the owner confirms the recipient and schedule. Facebook posting remains manual.
