#!/usr/bin/bash
# bootguard 預設只確認系統有開到 multi-user.target，登入畫面黑屏也會算成功。
# 等待時間加上觀察時間要小於 bootguard 的 CHECK_TIMEOUT（120 秒）。
exec /usr/bin/bootc-evidence check-boot --wait 90 --settle 10
