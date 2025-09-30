import requests
import logging
import time
import threading
from datetime import datetime, timedelta
from .base import BaseNotifier

class WhatsAppNotifier(BaseNotifier):
    def __init__(self, config):
        super().__init__()
        # URL YANG BENAR sesuai Postman
        self.api_url = config.get("api_url", "https://api.kirimi.id/v1/send-message")
        self.user_code = config.get("user_code")
        self.secret = config.get("secret")
        self.device_id = config.get("device_id")
        self.enabled = config.get("enabled", True)
        self.timeout = config.get("timeout", 15)
        self.logger = logging.getLogger(__name__)
        
        # Tracking untuk delay pengiriman
        self.last_sent_time = None
        self.delay_minutes = 10  # Delay 10 menit
        self.send_lock = threading.Lock()  # Thread safety
        
        if not (self.user_code and self.secret and self.device_id):
            self.logger.warning("⚠️ WhatsApp credentials not configured")
            self.enabled = False

    def send_patient_notification(self, patient: dict) -> bool:
        """Kirim notifikasi dengan delay 10 menit antar pengiriman"""
        if not self.enabled:
            return False
            
        whatsapp_number = patient.get("whatsapp_number")
        if not whatsapp_number:
            self.logger.warning("⚠️ Doctor %s has no WhatsApp number", patient["nm_dokter"])
            return False

        # Implementasi delay 10 menit
        with self.send_lock:
            current_time = datetime.now()
            
            if self.last_sent_time:
                time_since_last = current_time - self.last_sent_time
                required_delay = timedelta(minutes=self.delay_minutes)
                
                if time_since_last < required_delay:
                    remaining_wait = required_delay - time_since_last
                    wait_seconds = int(remaining_wait.total_seconds())
                    
                    self.logger.info(
                        "⏳ Rate limiting: waiting %d seconds (%.1f minutes) before sending to Dr. %s",
                        wait_seconds,
                        wait_seconds / 60,
                        patient["nm_dokter"]
                    )
                    
                    # Sleep untuk menunggu
                    time.sleep(wait_seconds)
                    current_time = datetime.now()  # Update waktu setelah sleep
            
            # Update waktu terakhir pengiriman
            self.last_sent_time = current_time

        formatted_number = self._format_phone_number(whatsapp_number)
        
        # PAYLOAD FORMAT SAMA DENGAN POSTMAN
        payload = {
            "user_code": self.user_code,
            "secret": self.secret,
            "device_id": self.device_id,
            "receiver": formatted_number,
            "message": self._format_message(patient)
        }
        
        headers = {"Content-Type": "application/json"}

        try:
            self.logger.info("📤 Sending WhatsApp to %s", formatted_number)
            response = requests.post(
                self.api_url,
                json=payload,
                headers=headers,
                timeout=self.timeout
            )
            
            self.logger.info(f"WhatsApp API Response: Status {response.status_code}, Body: {response.text}")
            
            if response.status_code == 200:
                result = response.json()
                if result.get("success") == True:
                    self.logger.info(
                        "✅ WhatsApp sent to Dr. %s — Patient: %s (sent at %s)",
                        patient["nm_dokter"],
                        patient["nm_pasien"],
                        self.last_sent_time.strftime('%d/%m/%Y %H:%M:%S')
                    )
                    return True
            
            self.logger.error(
                "❌ WhatsApp failed for Dr. %s: HTTP %s - %s",
                patient["nm_dokter"],
                response.status_code,
                response.text
            )
            return False
            
        except requests.exceptions.RequestException as err:
            self.logger.error(
                "❌ WhatsApp request failed for Dr. %s: %s",
                patient["nm_dokter"],
                err
            )
            return False

    def _format_phone_number(self, phone: str) -> str:
        """Format nomor telepon"""
        if not phone:
            return ""
        
        clean_phone = ''.join(filter(str.isdigit, str(phone)))
        
        if clean_phone.startswith('0'):
            return clean_phone  # Format: 085758779026
        elif clean_phone.startswith('62'):
            return clean_phone[2:]  # Convert 6285758779026 -> 085758779026
        else:
            return clean_phone

    def get_next_available_time(self) -> datetime:
        """Mendapatkan waktu kapan pesan selanjutnya bisa dikirim"""
        if not self.last_sent_time:
            return datetime.now()
        
        next_time = self.last_sent_time + timedelta(minutes=self.delay_minutes)
        return next_time

    def get_remaining_wait_time(self) -> int:
        """Mendapatkan sisa waktu tunggu dalam detik"""
        if not self.last_sent_time:
            return 0
        
        next_time = self.get_next_available_time()
        current_time = datetime.now()
        
        if current_time >= next_time:
            return 0
        
        remaining = next_time - current_time
        return int(remaining.total_seconds())

    def _format_message(self, patient: dict) -> str:
        """Format pesan dengan template yang bervariasi untuk menghindari spam"""
        # Format tanggal
        tgl_masuk = patient.get('tgl_masuk', datetime.now())
        if isinstance(tgl_masuk, str):
            try:
                tgl_masuk = datetime.strptime(tgl_masuk, '%Y-%m-%d %H:%M:%S')
            except:
                tgl_masuk = datetime.now()

        # Array template yang bervariasi untuk menghindari spam
        templates = [
            # Template 1 - Format Standard
            f"""*PASIEN BARU RAWAT INAP - DPJP ASSIGNED*

*DPJP:* {patient.get('nm_dokter', 'N/A')}
*Nama Pasien:* {patient.get('nm_pasien', 'N/A')}
*Jenis Kelamin:* {patient.get('jenis_kelamin', 'N/A')}
*No. Rawat:* {patient.get('no_rawat', 'N/A')}
*No. Rekam Medis:* {patient.get('no_rkm_medis', 'N/A')}
*Penanggung Jawab:* {patient.get('penanggung_jawab', 'N/A')}

*Kamar:* {patient.get('kd_kamar', 'N/A')}
*Bangsal:* {patient.get('nm_bangsal', 'N/A')} (Kode: {patient.get('kd_bangsal', 'N/A')})

*Tanggal Masuk:* {tgl_masuk.strftime('%d/%m/%Y %H:%M WIB')}
*Diagnosa Awal:* {patient.get('diagnosa_awal', 'N/A')}

Notifikasi: {datetime.now().strftime('%d/%m/%Y %H:%M WIB')}

_Notifikasi otomatis Kamar Inap-RSBW_""",

            # Template 2 - Format Ringkas
            f"""*NOTIFIKASI RAWAT INAP BARU*

Dr. {patient.get('nm_dokter', 'N/A')} sebagai DPJP untuk:
- Pasien: {patient.get('nm_pasien', 'N/A')} ({patient.get('jenis_kelamin', 'N/A')})
- No Rawat: {patient.get('no_rawat', 'N/A')}
- RM: {patient.get('no_rkm_medis', 'N/A')}
- Penjab: {patient.get('penanggung_jawab', 'N/A')}
- Lokasi: Kamar {patient.get('kd_kamar', 'N/A')}, {patient.get('nm_bangsal', 'N/A')}
- Masuk: {tgl_masuk.strftime('%d/%m/%Y %H:%M WIB')}
- Diagnosa: {patient.get('diagnosa_awal', 'N/A')}

Mohon segera kunjungi pasien.
RS Bumi Waras - {datetime.now().strftime('%d/%m/%Y %H:%M WIB')}""",

            # Template 3 - Format Tabel
            f"""*ASSIGNMENT DPJP RAWAT INAP*

DOKTER PENANGGUNG JAWAB
{patient.get('nm_dokter', 'N/A')}

DATA PASIEN
Nama      : {patient.get('nm_pasien', 'N/A')}
Gender    : {patient.get('jenis_kelamin', 'N/A')}
No Rawat  : {patient.get('no_rawat', 'N/A')}
No RM     : {patient.get('no_rkm_medis', 'N/A')}
Penjab    : {patient.get('penanggung_jawab', 'N/A')}

LOKASI PERAWATAN
Kamar     : {patient.get('kd_kamar', 'N/A')}
Bangsal   : {patient.get('nm_bangsal', 'N/A')} ({patient.get('kd_bangsal', 'N/A')})

WAKTU DAN KONDISI
Masuk     : {tgl_masuk.strftime('%d/%m/%Y %H:%M WIB')}
Diagnosa  : {patient.get('diagnosa_awal', 'N/A')}

System Alert - RSBW Kamar Inap""",

            # Template 4 - Format Casual  
            f"""*INFO PASIEN BARU*

Halo Dr. {patient.get('nm_dokter', 'N/A')},

Ada pasien baru yang perlu perhatian:

{patient.get('nm_pasien', 'N/A')} ({patient.get('jenis_kelamin', 'N/A')})
Rawat: {patient.get('no_rawat', 'N/A')} | RM: {patient.get('no_rkm_medis', 'N/A')}
Penjab: {patient.get('penanggung_jawab', 'N/A')}
Kamar: {patient.get('kd_kamar', 'N/A')} - {patient.get('nm_bangsal', 'N/A')}
Masuk: {tgl_masuk.strftime('%d/%m/%Y %H:%M WIB')}

Diagnosa awal: {patient.get('diagnosa_awal', 'N/A')}

Mohon kunjungi saat ada waktu.
Terima kasih.

Tim Rawat Inap RSBW""",

            # Template 5 - Format Professional/Medical
            f"""*MEDICAL NOTIFICATION - INPATIENT ADMISSION*

ATTENDING PHYSICIAN: Dr. {patient.get('nm_dokter', 'N/A')}

PATIENT DETAILS:
→ Name: {patient.get('nm_pasien', 'N/A')}
→ Sex: {patient.get('jenis_kelamin', 'N/A')}
→ Admission No: {patient.get('no_rawat', 'N/A')}
→ Medical Record: {patient.get('no_rkm_medis', 'N/A')}
→ Insurance: {patient.get('penanggung_jawab', 'N/A')}

WARD ASSIGNMENT:
→ Room: {patient.get('kd_kamar', 'N/A')}
→ Unit: {patient.get('nm_bangsal', 'N/A')} ({patient.get('kd_bangsal', 'N/A')})

CLINICAL INFORMATION:
→ Admission Date: {tgl_masuk.strftime('%d/%m/%Y %H:%M WIB')}
→ Working Diagnosis: {patient.get('diagnosa_awal', 'N/A')}

Generated: {datetime.now().strftime('%d/%m/%Y %H:%M WIB')}
RS Bumi Waras """,

            # Template 6 - Format Narrative/Paragraph
            f"""*LAPORAN MASUK RAWAT INAP*

Kepada Dr. {patient.get('nm_dokter', 'N/A')}, dengan ini dilaporkan bahwa seorang pasien bernama {patient.get('nm_pasien', 'N/A')} berjenis kelamin {patient.get('jenis_kelamin', 'N/A')} telah dirawat inap pada tanggal {tgl_masuk.strftime('%d/%m/%Y %H:%M WIB')}.

Pasien tersebut memiliki nomor rawat {patient.get('no_rawat', 'N/A')} dengan nomor rekam medis {patient.get('no_rkm_medis', 'N/A')} dan ditempatkan di ruang {patient.get('kd_kamar', 'N/A')}, bangsal {patient.get('nm_bangsal', 'N/A')}. Perawatan ditanggung oleh {patient.get('penanggung_jawab', 'N/A')}.

Berdasarkan pemeriksaan awal, pasien didiagnosa dengan {patient.get('diagnosa_awal', 'N/A')} dan memerlukan perawatan rawat inap di bawah pengawasan dokter penanggung jawab.

Demikian laporan ini disampaikan untuk ditindaklanjuti.

Salam,
Administrasi Rawat Inap RSBW
{datetime.now().strftime('%d/%m/%Y %H:%M WIB')}"""
        ]
        
        # Pilih template berdasarkan hash dari no_rawat untuk konsistensi per pasien
        template_index = hash(patient.get('no_rawat', '')) % len(templates)
        
        # Log template yang dipilih untuk debugging
        self.logger.info(f"Using template {template_index + 1} for patient {patient.get('no_rawat', 'N/A')}")
        
        return templates[template_index]
