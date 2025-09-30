#!/usr/bin/env python3

import os
import sys
import time
import schedule

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from database.connection import DatabaseManager
from database.queries import PatientQueries
# from notifiers.telegram import TelegramNotifier  # DINONAKTIFKAN
from notifiers.whatsapp import WhatsAppNotifier
from utils.logger import get_logger
from utils.config import Config

LOCK_FILE = "notifikasi_lock.pid"

class HospitalNotificationQueueMonitor:
    def __init__(self):
        """Initialize sistem monitoring notifikasi rawat inap"""
        self.config = Config()
        self.logger = get_logger(__name__)
        self.db_manager = DatabaseManager(self.config.database)
        self.patient_queries = PatientQueries(self.db_manager)
        
        # HANYA WHATSAPP, TELEGRAM DINONAKTIFKAN
        # self.telegram = TelegramNotifier(self.config.telegram)
        self.whatsapp = WhatsAppNotifier(self.config.whatsapp)

    def test_connections(self):
        """Test semua koneksi saat startup"""
        self.logger.info("🔍 Testing connections...")
        
        # Test database connection
        try:
            if self.db_manager.test_connection():
                self.logger.info("✅ Database connection OK")
            else:
                self.logger.error("❌ Database connection failed")
        except Exception as e:
            self.logger.error(f"❌ Database connection error: {e}")
        
        # SKIP TELEGRAM TEST
        self.logger.info("📱 Telegram testing SKIPPED (disabled)")
        
        # WhatsApp - cek konfigurasi
        try:
            if self.whatsapp.enabled:
                self.logger.info("✅ WhatsApp notification enabled")
            else:
                self.logger.warning("⚠️ WhatsApp notification disabled")
        except Exception as e:
            self.logger.error(f"❌ WhatsApp configuration error: {e}")

    def _process_single_notification(self, notif: dict):
        """Process single notification - HANYA WHATSAPP"""
        notif_id = notif["notification_id"]
        
        try:
            self.logger.info(
                "📤 Processing notification %s for %s",
                notif_id,
                notif["nm_pasien"]
            )

            # HANYA WHATSAPP - TELEGRAM DINONAKTIFKAN
            whatsapp_sent = False
            
            # Try WhatsApp
            try:
                if notif.get("whatsapp_number"):
                    whatsapp_sent = self.whatsapp.send_patient_notification(notif)
                    if whatsapp_sent:
                        self.logger.info("✅ WhatsApp sent successfully")
                    else:
                        self.logger.warning("⚠️ WhatsApp send failed")
                else:
                    self.logger.warning("⚠️ Doctor %s has no WhatsApp number", notif["nm_dokter"])
            except Exception as e:
                self.logger.error("❌ WhatsApp send error: %s", e)

            # Update status based on WhatsApp result only
            if whatsapp_sent:
                self.patient_queries.update_notification_status(notif_id, "sent")
                self.logger.info("✅ Notification %s sent via WhatsApp", notif_id)
            else:
                error_msg = "Failed to send via WhatsApp or doctor has no WhatsApp number"
                self.patient_queries.update_notification_status(notif_id, "failed", error_msg)
                self.logger.error("❌ Notification %s failed: %s", notif_id, error_msg)
                
        except Exception as err:
            self.patient_queries.update_notification_status(notif_id, "failed", str(err))
            self.logger.error("💥 Error processing notification %s: %s", notif_id, err)

    # Sisanya tetap sama...
    def process_notification_queue(self):
        """Ambil notifikasi pending, kirim WhatsApp, update status."""
        try:
            self.logger.info("🔍 Checking notification queue…")
            pending = self.patient_queries.get_pending_notifications()
            notif_ids = [notif.get("notification_id") for notif in pending]
            self.logger.info(f"--- NOTIFIKASI DIAMBIL ({len(pending)}): {notif_ids}")

            if not pending:
                self.logger.info("ℹ️ No pending notifications")
                return

            self.logger.info("🆕 Found %s pending notifications", len(pending))
            for notif in pending:
                self._process_single_notification(notif)

        except Exception as err:
            self.logger.error("❌ Error processing queue: %s", err)
    
    # start_monitoring dan method lainnya tetap sama
    def start_monitoring(self):
        """Start monitoring dengan connection test awal"""
        # Prevent double instance!
        if os.path.exists(LOCK_FILE):
            print("⚠️ Sudah ada proses notifikasi berjalan. Hanya boleh satu instance!")
            sys.exit(1)

        with open(LOCK_FILE, "w") as f:
            f.write(str(os.getpid()))

        try:
            self.test_connections()
            interval = self.config.app.get("check_interval", 10)
            self.logger.info("🚀 Monitor started — interval %s s (WhatsApp only)", interval)

            schedule.every(interval).seconds.do(self.process_notification_queue)
            self.process_notification_queue()

            while True:
                try:
                    schedule.run_pending()
                    time.sleep(1)
                except KeyboardInterrupt:
                    self.logger.info("🛑 Stopped by user")
                    break
                except Exception as err:
                    self.logger.error("💥 Runtime error: %s", err)
                    time.sleep(5)
        finally:
            if os.path.exists(LOCK_FILE):
                os.remove(LOCK_FILE)

if __name__ == "__main__":
    try:
        monitor = HospitalNotificationQueueMonitor()
        monitor.start_monitoring()
    except KeyboardInterrupt:
        print("\n🛑 Application stopped by user")
    except Exception as e:
        print(f"💥 Fatal application error: {e}")
        sys.exit(1)
