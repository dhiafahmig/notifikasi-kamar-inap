#!/usr/bin/env python3

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from database.connection import DatabaseManager
# from notifiers.telegram import TelegramNotifier  # DINONAKTIFKAN
from notifiers.whatsapp import WhatsAppNotifier
from utils.config import Config

def main():
    config = Config()
    
    print("🔍 Testing Hospital Notification System...")
    print("=" * 50)
    
    # Test database
    print("\n📊 Testing database connection...")
    try:
        db = DatabaseManager(config.database)
        if db.test_connection():
            print("✅ Database connection OK")
        else:
            print("❌ Database connection failed")
    except Exception as e:
        print(f"❌ Database error: {e}")
    
    # SKIP TELEGRAM TEST
    print("\n📱 Telegram testing SKIPPED (disabled)")
    
    # ✅ Test WhatsApp Only
    print("\n💬 Testing WhatsApp API (Kirimi.id)...")
    try:
        # Cek konfigurasi WhatsApp
        whatsapp_config = config.whatsapp
        if not whatsapp_config:
            print("❌ WhatsApp configuration not found in config.yaml")
            return
        
        # Cek kredensial
        user_code = whatsapp_config.get('user_code')
        secret = whatsapp_config.get('secret') 
        device_id = whatsapp_config.get('device_id')
        enabled = whatsapp_config.get('enabled', False)
        
        print(f"🔑 User Code: {'✅ Set' if user_code else '❌ Missing'}")
        print(f"🔐 Secret: {'✅ Set' if secret else '❌ Missing'}")
        print(f"📱 Device ID: {'✅ Set' if device_id else '❌ Missing'}")
        print(f"⚡ Enabled: {'✅ Yes' if enabled else '❌ No'}")
        
        if not enabled:
            print("⚠️ WhatsApp is disabled in config! Set enabled: true")
            return
            
        if not (user_code and secret and device_id):
            print("❌ WhatsApp credentials incomplete!")
            print("💡 Please fill user_code, secret, device_id in config.yaml")
            return
        
        # Initialize WhatsApp notifier
        whatsapp = WhatsAppNotifier(config.whatsapp)
        
        if not whatsapp.enabled:
            print("❌ WhatsApp notifier is disabled")
            return
        
        # Test dengan data sampel
        print(f"\n📤 Testing WhatsApp notification...")
        
        # Data pasien sampel untuk testing
        sample_patient = {
            'notification_id': 'TEST001',
            'no_rawat': '2025092300001',
            'notification_type': 'new_patient_dpjp',
            'kd_kamar': 'VIP-01',
            'kd_bangsal': 'VIP',
            'nm_bangsal': 'VIP',
            'diagnosa_awal': '🧪 Test WhatsApp Notification via Kirimi.id',
            'tgl_masuk': '2025-09-23 11:30:00',
            'no_rkm_medis': '123456',
            'nm_pasien': 'Test Patient WhatsApp',
            'jenis_kelamin': 'Laki-laki',
            'nm_dokter': 'Dr. Test WhatsApp',
            'whatsapp_number': device_id  # Kirim ke device_id sendiri untuk testing
        }
        
        print(f"📱 Sending test message to: {device_id}")
        
        if whatsapp.send_patient_notification(sample_patient):
            print("✅ WhatsApp test notification sent!")
            print("📲 Cek WhatsApp Anda untuk melihat pesan notifikasi pasien")
        else:
            print("❌ WhatsApp test notification failed")
            print("💡 Cek logs untuk detail error")
            
    except Exception as e:
        print(f"❌ WhatsApp error: {e}")
    
    print("\n" + "=" * 50)
    print("🏁 Testing completed!")

if __name__ == "__main__":
    main()
