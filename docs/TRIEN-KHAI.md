# Cài app chăm sóc lead lên VPS của trường

Máy: VPS InterData đặt tại Việt Nam, IP `103.195.238.114`, Ubuntu 24.04, giờ máy +07, người dùng `casa`. Trên máy đã có app CASA Mầm non (`/opt/casa-mamnon`, cổng 3000, Caddy lo HTTPS). App chăm sóc lead chạy **bên cạnh**, không đụng gì của app kia:

| | CASA Mầm non (đã có) | Chăm sóc lead (mới) |
|---|---|---|
| Mã | `/opt/casa-mamnon` | `/opt/casa-lead` |
| Dữ liệu | `/var/lib/casa-mamnon` | `/var/lib/casa-lead` |
| Dịch vụ | `casa-mamnon` | `casa-lead` |
| Cổng (chỉ trong máy) | 3000 | 8100 |
| Tên miền | `casa-school.duckdns.org` | `lead.casadeibambini.edu.vn` (từ 12/2026; tên cũ `lead.casadeibambini.edu.vn`, xem mục cuối) |

Chỗ chung duy nhất là Caddy. Tệp `/etc/caddy/Caddyfile` có dòng `import /etc/caddy/sites/*.caddy`, nên app này có **tệp riêng** `/etc/caddy/sites/casa-lead.caddy`; không sửa tệp chính, không đụng `casa-website.caddy`.

**Cách làm:** đăng nhập máy bằng `ssh casa@103.195.238.114`, rồi **dán từng dòng một**, chờ dấu nhắc hiện lại rồi mới dán dòng tiếp. Dán cả khối một lúc dễ hỏng mà không báo lỗi.

## 0. Chuẩn bị (làm trên điện thoại hoặc máy tính, không cần vào VPS)

1. **Bot Telegram riêng cho app**: trong Telegram nhắn `@BotFather` → `/newbot` → đặt tên (vd `Casa nhắc lead`) và username (vd `casa_lead_bot`). Giữ lại **token** (dạng `123456:ABC…`). Token là bí mật: không gửi vào nhóm chat, không dán vào kho mã.
2. **Tên miền**: đăng nhập ZoneDNS.vn, vào tên miền `casadeibambini.edu.vn`, thêm **một** bản ghi: Tên `lead`, Loại `A`, Giá trị `103.195.238.114`, TTL để mặc định.

## 1. Cài Python và lấy mã

```bash
sudo apt-get update
sudo apt-get install -y python3-venv git sqlite3
python3 --version
```

Dòng cuối phải in `Python 3.12` trở lên.

Kho mã là `pichu124/pichu124-casa-lead`. Máy dùng một **khoá chỉ đọc** (deploy key) để kéo mã, nên vẫn chạy được nếu sau này chuyển kho sang riêng tư:

```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/casa-lead-deploy -C "vps casa-lead"
cat ~/.ssh/casa-lead-deploy.pub
```

Chép dòng in ra. Trên GitHub mở kho `pichu124-casa-lead` → **Settings → Deploy keys → Add deploy key**, dán vào, **không** tick "Allow write access", bấm **Add key**. Rồi trên VPS:

```bash
printf 'Host github-casa-lead\n  HostName github.com\n  User git\n  IdentityFile ~/.ssh/casa-lead-deploy\n  IdentitiesOnly yes\n' >> ~/.ssh/config
sudo mkdir -p /opt/casa-lead /var/lib/casa-lead
sudo chown casa:casa /opt/casa-lead /var/lib/casa-lead
chmod 700 /var/lib/casa-lead
git clone git@github-casa-lead:pichu124/pichu124-casa-lead.git /opt/casa-lead
cd /opt/casa-lead
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
./scripts/check.sh
```

Dòng cuối phải in `check.sh XANH`. Máy chỉ lấy nhánh `main`.

## 2. Cấu hình và tài khoản chủ

Tệp cấu hình chứa token Telegram, chỉ `root` và `casa` đọc được:

```bash
sudo install -m 640 -o root -g casa /dev/null /etc/casa-lead.env
sudo nano /etc/casa-lead.env
```

Gõ vào (thay `<…>`), lưu bằng Ctrl+O, Enter, thoát Ctrl+X:

```
CASA_LEAD_ENV=production
CASA_LEAD_DATA=/var/lib/casa-lead
CASA_LEAD_URL=https://lead.casadeibambini.edu.vn
TELEGRAM_BOT_TOKEN=<token BotFather đưa>
TELEGRAM_BOT_USERNAME=<username của bot, không có @>
```

Tạo tài khoản chủ **trước khi bật dịch vụ** (mật khẩu được hỏi ở dòng lệnh, không hiện ra):

```bash
cd /opt/casa-lead
CASA_LEAD_DATA=/var/lib/casa-lead .venv/bin/python scripts/tao_tai_khoan.py <tên đăng nhập> "<Tên chủ>"
```

Thử sao lưu một lần ngay, khi chưa có dữ liệu:

```bash
CASA_LEAD_DATA=/var/lib/casa-lead .venv/bin/python scripts/sao_luu.py
```

## 3. Dịch vụ tự bật lại

`--host 127.0.0.1`: app chỉ nghe trong máy; Caddy là cửa duy nhất ra Internet (tường lửa `ufw` cũng chỉ mở 22/80/443).

```bash
sudo tee /etc/systemd/system/casa-lead.service >/dev/null <<'UNIT'
[Unit]
Description=Casa cham soc lead
After=network.target

[Service]
Type=simple
User=casa
WorkingDirectory=/opt/casa-lead
EnvironmentFile=/etc/casa-lead.env
ExecStart=/opt/casa-lead/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8100 --proxy-headers --forwarded-allow-ips 127.0.0.1
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now casa-lead
curl -s http://127.0.0.1:8100/healthz; echo
```

Dòng cuối phải in `ok`. Không ra thì xem lỗi: `sudo journalctl -u casa-lead -n 50`.

## 4. HTTPS qua Caddy

Kiểm tra tên miền đã trỏ đúng máy (phải in `103.195.238.114  lead.casadeibambini.edu.vn`):

```bash
getent hosts lead.casadeibambini.edu.vn
```

Tạo tệp riêng cho app, từng dòng một (dòng dài dán vào dễ bị ngắt):

```bash
echo 'lead.casadeibambini.edu.vn {' | sudo tee /etc/caddy/sites/casa-lead.caddy
echo '    encode zstd gzip' | sudo tee -a /etc/caddy/sites/casa-lead.caddy
echo '    reverse_proxy 127.0.0.1:8100' | sudo tee -a /etc/caddy/sites/casa-lead.caddy
echo '}' | sudo tee -a /etc/caddy/sites/casa-lead.caddy
sudo caddy validate --config /etc/caddy/Caddyfile
```

Chỉ khi thấy `Valid configuration` mới nạp lại:

```bash
sudo systemctl reload caddy
curl -s https://lead.casadeibambini.edu.vn/healthz; echo
curl -sI https://casa-school.duckdns.org | head -1
```

Dòng đầu phải in `ok` (lần đầu chờ khoảng 1 phút để Caddy xin chứng chỉ); dòng sau kiểm app CASA Mầm non vẫn chạy.

Lỡ hỏng: `sudo rm /etc/caddy/sites/casa-lead.caddy && sudo systemctl reload caddy`.

## 5. Sao lưu ra Google Drive (mã hoá) và lịch chạy hằng ngày

Bản sao lưu trong `/var/lib/casa-lead/backups` nằm cùng ổ với dữ liệu gốc. Mỗi đêm máy đẩy thêm một bản **đã mã hoá** lên Google Drive của trường bằng `rclone`; Google và người mở Drive chỉ thấy tệp tên lạ.

**5a. Nối Google Drive** (`rclone config` trên VPS, đăng nhập Google trên một máy có trình duyệt):

```bash
sudo apt-get install -y rclone
rclone config
```

Trả lời: `n` → name `gdrive` → Storage `drive` → client_id, client_secret để trống → scope `3` (`drive.file`: rclone chỉ thấy tệp nó tạo) → service_account_file trống → advanced `n` → auto config **`n`**. Máy in lệnh `rclone authorize "drive" "…"`: chạy lệnh đó trên laptop (Windows: tải rclone ở rclone.org/downloads, giải nén, `.\rclone.exe authorize …`), đăng nhập Gmail của trường, cho phép, chép đoạn giữa `--->` và `<---End paste` dán vào VPS (đoạn này là chìa khoá Drive, không gửi ai, không cần lưu). Shared Drive `n` → `y` → `q`.

```bash
rclone mkdir gdrive:casa-sao-luu
rclone lsd gdrive:
```

**5b. Lớp mã hoá** (`rclone config` lần nữa): `n` → name `mahoa` → Storage `crypt` → remote `gdrive:casa-sao-luu` → hai câu tiếp Enter → mật khẩu `g`, Bits Enter.

> **Mật khẩu mã hoá phải lưu ở ít nhất hai nơi ngoài VPS** (trình quản lý mật khẩu, giấy trong két). Mất nó thì mọi bản trên Drive không mở được. Không gửi qua chat.

Rồi `y` → mật khẩu thứ hai (salt) `n` → advanced `n` → `y` → `q`. Thử:

```bash
echo "thu" > /tmp/thu.txt && rclone copy /tmp/thu.txt mahoa: && rclone cat mahoa:thu.txt
rclone ls gdrive:casa-sao-luu
rclone delete mahoa:thu.txt && rm /tmp/thu.txt
```

Qua `mahoa:` đọc được `thu`; trên `gdrive:` chỉ thấy tên đã mã hoá.

**5c. Lịch chạy** (giữ nguyên dòng sao lưu 02:00 của CASA Mầm non). Dán từng lệnh, mỗi lệnh một dòng:

```bash
crontab -l > ~/crontab-truoc-casa-lead.txt
(crontab -l; echo '15 2 * * * cd /opt/casa-lead && CASA_LEAD_DATA=/var/lib/casa-lead .venv/bin/python scripts/sao_luu.py >> /home/casa/sao-luu-lead.log 2>&1 && rclone copy /var/lib/casa-lead/backups mahoa:casa-lead >> /home/casa/sao-luu-lead.log 2>&1') | crontab -
(crontab -l; echo '0 8 * * 1-5 cd /opt/casa-lead && set -a && . /etc/casa-lead.env && set +a && .venv/bin/python -m app.nhac_sang >> /home/casa/nhac-sang.log 2>&1') | crontab -
(crontab -l; echo '*/5 7-21 * * * cd /opt/casa-lead && set -a && . /etc/casa-lead.env && set +a && .venv/bin/python -m app.dong_bo_messenger >> /home/casa/messenger.log 2>&1') | crontab -
(crontab -l; echo '5 7 * * * cd /opt/casa-lead && set -a && . /etc/casa-lead.env && set +a && .venv/bin/python -m app.kiem_tra_sao_luu >> /home/casa/kiem-tra-sao-luu.log 2>&1') | crontab -
(crontab -l; echo '10 8 * * * cd /opt/casa-lead && set -a && . /etc/casa-lead.env && set +a && .venv/bin/python -m app.bao_cao_thang >> /home/casa/bao-cao-thang.log 2>&1') | crontab -
crontab -l
```

Dòng 1: 02:15 mỗi đêm sao lưu, kiểm tra bản sao, dọn bản cũ (giữ mọi bản 2 ngày, mỗi ngày một bản trong 14 ngày, mỗi tháng một bản trong 12 tháng), rồi đẩy lên Drive. `rclone copy` chỉ thêm, **không bao giờ xoá trên Drive**: VPS bị phá thì bản trên Drive vẫn còn. Dòng 2: tin nhắc 8:00 thứ 2 – thứ 6 (app tự bỏ ngày lễ trong mục Ngày nghỉ). Dòng 3: mỗi 5 phút từ 7:00 tới 21:55, mọi ngày, lấy tab Leads của bot Messenger về app và báo vào nhóm Telegram (chưa nối nhóm thì báo riêng cho chủ) khi có phụ huynh mới để SĐT chờ giao sale; mỗi người báo một lần, lần chạy đầu chỉ ghi nhớ. Dòng 4: 7:05 mỗi sáng kiểm bản sao lưu đêm qua của casa-lead và CASA Mầm non có trên VPS và trên Drive (`rclone lsf mahoa:…`); thiếu thì báo nhóm Telegram (chưa nối nhóm thì chủ), đủ thì im lặng; riêng sáng thứ 2 gửi tổng kết 7 đêm để biết việc kiểm vẫn chạy. Chạy thử: `.venv/bin/python -m app.kiem_tra_sao_luu --thu`. Dòng 5: 8:10 mỗi ngày, nhưng chỉ ngày làm việc đầu tiên của tháng (ngày 1 rơi vào thứ 7, CN hay ngày lễ trong mục Ngày nghỉ thì dời) mới gửi bản tóm tắt báo cáo THÁNG TRƯỚC vào nhóm Telegram quản lý (chưa nối nhóm thì chủ): phễu so với tháng trước nữa, theo nguồn, theo cơ sở, top 3 chiến dịch, không tên, không SĐT; mỗi nơi nhận một lần mỗi tháng; hôm đó gửi lỗi (VPS tắt, Telegram lỗi) thì cron các ngày sau gửi bù tới ngày 10, hoặc chạy lại tay `.venv/bin/python -m app.bao_cao_thang`. Cùng nội dung với nút **Chép bản tóm tắt** ở Quản trị → Báo cáo tháng. Xem trước: `.venv/bin/python -m app.bao_cao_thang --thu --thang 2026-11`.

Chạy thử ngay:

```bash
cd /opt/casa-lead && CASA_LEAD_DATA=/var/lib/casa-lead .venv/bin/python scripts/sao_luu.py && rclone copy /var/lib/casa-lead/backups mahoa:casa-lead
rclone ls mahoa:casa-lead
set -a && . /etc/casa-lead.env && set +a && .venv/bin/python -m app.nhac_sang --thu
```

**CASA Mầm non dùng chung lớp mã hoá này** (cùng mật khẩu, thư mục `casa-mamnon`): dòng cron 02:00 của app đó được nối thêm `; rclone copy /var/lib/casa-mamnon/backups mahoa:casa-mamnon >> /home/casa/backup-casa.log 2>&1`. Đã thử khôi phục bằng mật khẩu đã lưu trên một máy khác (16/11/2026): đạt.

**Lấy lại dữ liệu từ Drive** (VPS mới hoặc máy khác): cài rclone, tạo lại `gdrive` và `mahoa` như trên với **đúng mật khẩu đã lưu** (mật khẩu thứ hai vẫn để trống), rồi:

```bash
rclone ls mahoa:casa-lead
rclone copy mahoa:casa-lead/<tên bản muốn lấy> /tmp/khoi-phuc/
sudo systemctl stop casa-lead
mv /var/lib/casa-lead/casa-lead.db /var/lib/casa-lead/casa-lead.db.cu 2>/dev/null; rm -f /var/lib/casa-lead/casa-lead.db-wal /var/lib/casa-lead/casa-lead.db-shm
cp /tmp/khoi-phuc/<tên bản> /var/lib/casa-lead/casa-lead.db && chmod 600 /var/lib/casa-lead/casa-lead.db
sudo systemctl start casa-lead
```

## 5b. Đọc lead Messenger từ Sheet của bot

App đọc tab `Leads` qua chính web app Apps Script mà bot dùng để ghi, bằng một **token đọc riêng** (token ghi của bot không đọc được). Không cần Google Cloud.

1. Trong Apps Script của Sheet: dán script mới và thêm Script Property `LEADS_READ_TOKEN`, theo repo bot `docs/google-sheet-leads.md` **mục 9**. Deploy **New version** (URL web app giữ nguyên).
2. Trên VPS, thêm hai dòng vào `/etc/casa-lead.env` (`sudo nano /etc/casa-lead.env`):

   ```
   LEADS_SHEET_WEBHOOK_URL=<URL web app, giống biến cùng tên của bot trên Render>
   LEADS_READ_TOKEN=<đúng chuỗi đã đặt cho LEADS_READ_TOKEN ở bước 1>
   ```

3. `sudo systemctl restart casa-lead`, mở **Quản trị → Messenger chưa nhận**: phải thấy các phụ huynh đã để SĐT cho bot. Lỗi thì màn hình in lý do (sai token, script cũ…).

App lấy lại tab Leads mỗi 5 phút từ 7:00 tới 21:55 (cron `app.dong_bo_messenger`, mục 5c, kèm tin báo phụ huynh mới chờ giao), mỗi khi chủ mở màn này (cách nhau ít nhất 1 phút) và trước tin nhắc 8:00. Không ghi gì vào Sheet.

## 5d. Đọc đăng ký tham quan từ website

App đọc tệp `/var/lib/casa-website/dang-ky.jsonl` mà dịch vụ form của website (repo `pichu124-casa-website`) ghi trên cùng VPS. App **chỉ đọc**, không ghi, không xoá, không gọi dịch vụ form. Website tắt hay app tắt thì bên kia vẫn chạy bình thường.

Làm một lần, theo thứ tự:

1. Cập nhật website lên bản có quyền đọc theo nhóm (repo website, QUYET-DINH Q43), rồi cài lại dịch vụ form. Bước này đổi tệp đăng ký sang 0640, thư mục sang 0750, và tệp mật khẩu `form.env` sang chỉ root:

   ```bash
   sudo bash /opt/casa-website/src/deploy/cai-dich-vu-form.sh
   ```

2. Cho user `casa` (chạy app này) vào nhóm `casa-form` để đọc được tệp. Nhóm này chỉ đọc được dữ liệu đăng ký, không đọc được mật khẩu email của form:

   ```bash
   sudo usermod -aG casa-form casa
   sudo systemctl restart casa-lead
   ```

3. Kiểm tra (in `đọc được` là đạt; chưa có đăng ký nào thì tệp chưa tồn tại, đợi có đăng ký đầu tiên):

   ```bash
   sudo -u casa test -r /var/lib/casa-website/dang-ky.jsonl && echo "đọc được"
   ```

4. Mở **Quản trị → Website chưa nhận**: thấy các phụ huynh đã đăng ký trên website. Đăng ký thử (tên "Thử nghiệm website", SĐT 0900000000) thì bấm **Bỏ qua**.

Đặt tệp ở chỗ khác thì thêm `CASA_WEBSITE_DANG_KY=<đường dẫn>` vào `/etc/casa-lead.env`. Không cần thêm dòng cron: cron 5 phút của Messenger (mục 5c) đọc luôn tệp này và báo nhóm Telegram khi có đăng ký mới (mỗi đăng ký báo một lần, lần chạy đầu chỉ ghi nhớ, tin không có SĐT). Cron chạy bằng user `casa` nên nhận nhóm mới từ lần chạy kế tiếp.

## 5e. Nhập phụ huynh từ CRM Google Sheets cũ (làm một lần)

Script `scripts/nhap_crm_cu.py` nhập phụ huynh từ tệp "2026 CRM MARKETING" (trang ContactDetails). Quy tắc đổi cơ sở, nguồn, sale ghi ở đầu script. Lead nhập vào **tạm dừng nhắc** (không làm ngập tab Hôm nay); chủ bật lại từng lead nếu muốn chăm sóc tiếp. SĐT đã có trong app thì bỏ qua, chạy lại không nhập trùng.

1. Trên máy tính: mở tệp CRM, chọn trang **ContactDetails(MKT)**, Tệp → Tải xuống → **CSV**. Tệp có tên, SĐT phụ huynh: không gửi qua Zalo hay email.
2. Chép lên VPS (thay `<tệp>` bằng tên tệp vừa tải):

   ```bash
   scp "<tệp>.csv" casa@103.195.238.114:/home/casa/crm-cu.csv
   ```

3. Trên VPS: sao lưu, chạy thử (chỉ in số đếm, không ghi gì), xem số đếm có hợp lý không:

   ```bash
   cd /opt/casa-lead && CASA_LEAD_DATA=/var/lib/casa-lead .venv/bin/python scripts/sao_luu.py
   CASA_LEAD_DATA=/var/lib/casa-lead .venv/bin/python scripts/nhap_crm_cu.py /home/casa/crm-cu.csv
   ```

4. Ghi thật, rồi xoá tệp CSV:

   ```bash
   CASA_LEAD_DATA=/var/lib/casa-lead .venv/bin/python scripts/nhap_crm_cu.py /home/casa/crm-cu.csv --ghi
   rm /home/casa/crm-cu.csv
   ```

Báo cáo tháng (Quản trị → Báo cáo tháng) tính các lead này vào đúng tháng phụ huynh quan tâm (4–9/2026).

## 6. Dùng thử

Mở https://lead.casadeibambini.edu.vn trên điện thoại, đăng nhập tài khoản chủ.

1. **Tài khoản → Nối Telegram**, làm theo 3 bước trên màn hình.
2. **Quản trị**: tạo tài khoản cho từng sale (tên đăng nhập không dấu, mật khẩu ban đầu ít nhất 8 ký tự), gửi cho họ, dặn đổi lại ở mục Tài khoản và nối Telegram.
3. Trên điện thoại: menu trình duyệt → **Thêm vào màn hình chính** để mở như một app.

## Cập nhật mã về sau

**Lệnh tắt (khuyên dùng).** Làm một lần, chép script ra ngoài kho mã (git pull mà sửa đúng tệp đang chạy thì bash đọc
hỏng):

```bash
cp /opt/casa-lead/scripts/cap-nhat-vps.sh ~/cap-nhat-lead.sh && chmod +x ~/cap-nhat-lead.sh
```

Từ đó mỗi lần chỉ cần `~/cap-nhat-lead.sh`, đứng ở thư mục nào cũng được (script tự vào `/opt/casa-lead`). Script ghi
lại bản đang chạy, sao lưu, `git pull`, cài thư viện nếu `requirements` đổi, chạy `check.sh` (đỏ thì dừng, không khởi
động lại), khởi động lại và kiểm `/healthz`. Script báo khi chính nó có bản mới để chép lại.

Làm tay từng bước (giống hệt lệnh tắt):

```bash
cd /opt/casa-lead
CASA_LEAD_DATA=/var/lib/casa-lead .venv/bin/python scripts/sao_luu.py
git pull
.venv/bin/pip install -r requirements-dev.txt
./scripts/check.sh
sudo systemctl restart casa-lead
curl -s http://127.0.0.1:8100/healthz
```

## Đổi tên miền: `casa-lead.duckdns.org` → `lead.casadeibambini.edu.vn` (12/2026)

Máy chủ có sẵn từ trước dùng tên DuckDNS. Đổi sang tên miền của trường theo thứ tự dưới đây. Trong lúc chuyển, **cả hai
tên cùng chạy**; dữ liệu, tài khoản, nối Telegram giữ nguyên (nằm trong cơ sở dữ liệu, không theo tên miền).

1. **DNS** (ZoneDNS.vn, tên miền `casadeibambini.edu.vn`): thêm **một** bản ghi Tên `lead`, Loại `A`, Giá trị
   `103.195.238.114`. Không sửa bản ghi nào khác. Kiểm tra trên VPS (phải in `103.195.238.114 …`; chưa có thì chờ
   5–30 phút):

   ```bash
   getent hosts lead.casadeibambini.edu.vn
   ```

2. **Caddy**: thêm tên mới vào dòng đầu tệp của app (chỉ sửa dòng đầu, các dòng khác giữ nguyên), kiểm, nạp lại:

   ```bash
   sudo cp /etc/caddy/sites/casa-lead.caddy ~/casa-lead.caddy.truoc-doi-ten
   sudo sed -i '1s/^casa-lead\.duckdns\.org {/lead.casadeibambini.edu.vn, casa-lead.duckdns.org {/' /etc/caddy/sites/casa-lead.caddy
   head -1 /etc/caddy/sites/casa-lead.caddy
   sudo caddy validate --config /etc/caddy/Caddyfile
   ```

   Dòng `head` phải in `lead.casadeibambini.edu.vn, casa-lead.duckdns.org {`. Chỉ khi thấy `Valid configuration`:

   ```bash
   sudo systemctl reload caddy
   curl -s https://lead.casadeibambini.edu.vn/healthz; echo
   curl -s https://casa-lead.duckdns.org/healthz; echo
   ```

   Cả hai dòng phải in `ok` (lần đầu chờ khoảng 1 phút để Caddy xin chứng chỉ cho tên mới).

3. **Địa chỉ trong tin Telegram** (cuối tin nhắc sáng, link báo cáo tháng) và lệnh tắt cập nhật:

   ```bash
   sudo sed -i 's#^CASA_LEAD_URL=.*#CASA_LEAD_URL=https://lead.casadeibambini.edu.vn#' /etc/casa-lead.env
   sudo grep '^CASA_LEAD_URL' /etc/casa-lead.env
   sudo systemctl restart casa-lead
   ```

   Lệnh tắt `~/cap-nhat-lead.sh` (bản từ 12/2026) tự lấy tên miền từ dòng này. Bản cũ thì chép lại:
   `cp /opt/casa-lead/scripts/cap-nhat-vps.sh ~/cap-nhat-lead.sh`.

4. **Báo sale và quản lý**: mở `https://lead.casadeibambini.edu.vn`, **đăng nhập lại** (mỗi tên miền giữ phiên
   đăng nhập riêng), **Thêm vào màn hình chính** lại rồi xoá biểu tượng cũ. Không cần nối lại Telegram.

5. **Chuyển hướng tên cũ** (khi mọi người đã dùng tên mới, hoặc làm luôn sau bước 4): ai mở tên cũ sẽ tự sang tên
   mới. Xem tệp trước: `cat /etc/caddy/sites/casa-lead.caddy`. Nếu ngoài dòng tên miền, `encode`, `reverse_proxy`
   và `}` còn dòng nào khác thì dừng, gửi người viết phần mềm. Không thì viết lại tệp thành hai khối:

   ```bash
   echo 'lead.casadeibambini.edu.vn {' | sudo tee /etc/caddy/sites/casa-lead.caddy
   echo '    encode zstd gzip' | sudo tee -a /etc/caddy/sites/casa-lead.caddy
   echo '    reverse_proxy 127.0.0.1:8100' | sudo tee -a /etc/caddy/sites/casa-lead.caddy
   echo '}' | sudo tee -a /etc/caddy/sites/casa-lead.caddy
   echo 'casa-lead.duckdns.org {' | sudo tee -a /etc/caddy/sites/casa-lead.caddy
   echo '    redir https://lead.casadeibambini.edu.vn{uri} permanent' | sudo tee -a /etc/caddy/sites/casa-lead.caddy
   echo '}' | sudo tee -a /etc/caddy/sites/casa-lead.caddy
   sudo caddy validate --config /etc/caddy/Caddyfile
   ```

   Chỉ khi thấy `Valid configuration`: `sudo systemctl reload caddy`, rồi `curl -sI https://casa-lead.duckdns.org/hom-nay | head -3`
   phải có `308` và `location: https://lead.casadeibambini.edu.vn/hom-nay`. Giữ tên DuckDNS (đừng xoá trên duckdns.org)
   để đường chuyển hướng còn chạy với biểu tượng cũ trên điện thoại ai chưa đổi.
