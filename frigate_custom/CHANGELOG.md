# 0.18.4-10

Home Assistant now pulls the tested amd64 image from GitHub Container Registry. This avoids embedding the locally built image in each new app backup. Restore requires access to the matching image on GHCR. Update in place to keep the same app ID, options and storage. The Frigate 0.18.4 base and the application code from 0.18.4-8 are unchanged.

# 0.18.4-8

Intel face crops now appear in the local Recent Recognitions list, including rejected probes. Assign a name manually in the face library. The journal can also copy up to 15 recent crops on request. The existing save_attempts limit applies. Access thresholds, the two-frame rule and MQTT remain unchanged.

# 0.18.4-7

After the Intel confirmation cooldown, a missing or rejected face uses retry_unknown_seconds again (1 second by default). Two fresh matching frames and the existing thresholds remain required. Added a Custom badge to the [Frigate icon](https://github.com/blakeblackshear/frigate-hass-addons/tree/master/frigate) under LICENSE-addons.

# 0.18.4-6

Optional Intel primary with two fresh confirmations, asynchronous Large and local visual review.

# 0.18.4-5

Compare native and Intel face sizes in source pixels using a shared sample ID and elapsed time. Only local diagnostic logs change. Retry intervals remain configurable in Frigate YAML.

# 0.18.4-4

Run Python compilation checks in GitHub Actions. Local builds now only copy files into the Frigate base image. No changes to permissions, recognition, MQTT or Coral settings.

# 0.18.4-3

USB Coral support and a handover mode that keeps the original cameras, face model, thresholds and MQTT settings. The optional Intel comparison only writes to local logs.

# 0.18.4-2

Use preview-frigate.db for new preview databases so Frigate creates a distinct backup before migrations. For an existing failed first start, edit only database.path in the preview config.yml to /config/preview-frigate.db before starting.

# 0.18.4-1

Prima versiune autonomă. Configurație proprie, import local al galeriei, MQTT separat între test și producție, Intel 0095 și YuNet cu reverificare la rezoluția originală.
