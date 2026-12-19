# Land Measure Pro React + Selenium DPT/BMA Fallback

## Run Selenium server

```powershell
cd <PROJECT_DIR>
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install flask flask-cors selenium webdriver-manager
python selenium_dpt_server.py
```

Server health check:

```text
http://127.0.0.1:5000/health
```

## Run React

Open another PowerShell:

```powershell
cd <PROJECT_DIR>
npm.cmd run dev
```

## Flow

1. Draw land polygon.
2. Press DPT.
3. Selenium tries DPT first.
4. Only when DPT explicitly identifies Bangkok through a visible result alert may Selenium open Bangkok City Plan GIS. Missing DPT records and timeouts are not Bangkok location evidence; the old bounding-box fallback is no longer used. API data is fetched from:
   - ArcGIS identify API: layer `ผังการใช้ประโยชน์ที่ดิน (Landuse Plan)`
   - CPUDD getCommandMent API by zone
5. React shows the BMA fallback data as tables. Pathum Thani PDF RAG excludes all BMA responses. For the new workflow see README.md.


## Progress UI Update

ปุ่มเดิม `DPT` ถูกเปลี่ยนชื่อเป็น `ตรวจสอบการใช้งาน` แล้ว

เมื่อกดปุ่ม ระบบจะแสดงเปอร์เซ็นต์การประมวลผลบนหน้าเว็บ เช่น เปิด Browser, ตรวจสอบ DPT, fallback ไปเว็บผังเมือง กทม., ดึง API และแสดงผลลัพธ์

Flask server เพิ่ม endpoint:

- `POST /open-dpt` เริ่มงานและคืน `job_id`
- `GET /job-status/<job_id>` ใช้ให้ React poll ความคืบหน้าและผลลัพธ์
