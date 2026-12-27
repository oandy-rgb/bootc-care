# bootc-care

給 bootc 桌面（Aurora、Bluefin、Bazzite、Fedora bootc）的健康工具：看狀態、問問題、系統壞掉時留下證據，讓 AI 找原因，由你決定要不要修。

- **問問看**：直接問「為什麼備份失敗？」「怎麼退版？」。用你已經登入的 Claude Code 或 Codex 回答，AI 只能查詢。
- **同意才修**：要修改時，AI 提出指令、影響和復原方式，經過固定規則和另一個 AI 檢查，你按同意才執行，跑完再確認結果。
- **狀態**：系統版本、失敗的服務、硬碟、備份。
- **故障證據**：比較新舊兩版的套件和錯誤 log，整理成一份報告。
- **試開機**：切換前先把映像開成用完就丟的虛擬機。
- **自動退版**（選用）：更新後進不了登入畫面，就自動換回舊版。用的是 [bootguard](https://github.com/agenticlinux/agenticlinux)。

圖形介面是一個 [Cockpit](https://cockpit-project.org/) 頁面，指令也都能單獨用。操作方式見[使用說明](files/usr/share/bootc-care/docs/guide.md)。

## 裝進你的映像

這是只放檔案的小映像，不是基底映像，所以用 `COPY --from`，原本的 `FROM` 不用改：

```dockerfile
FROM ghcr.io/ublue-os/aurora:stable

COPY --from=ghcr.io/oandy-rgb/bootc-care:latest /tools/ /

# 選用：自動退版。
COPY --from=ghcr.io/oandy-rgb/bootc-care:latest /bootguard/ /
RUN systemctl enable bootguard-boot.service bootguard-check.service bootguard-arm.service
```

需要映像裡有 Python 3、rpm-ostree 和 Cockpit bridge，試開機另外需要 [bcvk](https://github.com/bootc-dev/bcvk)。Aurora DX 都已內建。目前只有 x86_64。

`latest` 會跟著 main 變動。想固定版本就改用 digest。

## 開發

```bash
./check.sh                          # 測試
podman build -t bootc-care:dev .    # 建映像，會一起跑 bootguard 的測試
```

`patches/` 是還沒進上游的 bootguard 修正，每個檔案開頭有說明原因。

授權：Apache-2.0。bootguard 的授權和著作權屬於原作者。
