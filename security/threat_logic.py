import time
import json
import os

class ThreatDetector:
    def __init__(self, config_path='config.json'):
        self.track_history = {} # track_id -> {start_time, zone, last_seen}
        self.loiter_threshold = 5.0
        self.cleanup_interval = 10.0
        self.load_config(config_path)

    def load_config(self, config_path):
        if not os.path.exists(config_path):
            return
        try:
            with open(config_path, 'r') as f:
                config = json.load(f)
                td_config = config.get('threat_detection', {})
                self.loiter_threshold = td_config.get('loiter_threshold', 5.0)
                self.cleanup_interval = td_config.get('cleanup_interval', 10.0)
        except Exception as e:
            print(f"Error loading threat detection config: {e}")

    def detect_threats(self, track_id, current_zone):
        threats = []
        current_time = time.time()
        
        if track_id not in self.track_history:
            self.track_history[track_id] = {
                "start_time": current_time,
                "zone": current_zone,
                "last_seen": current_time
            }
        else:
            history = self.track_history[track_id]
            # Check if zone changed
            if history['zone'] != current_zone:
                history['zone'] = current_zone
                history['start_time'] = current_time # Reset timer
            
            history['last_seen'] = current_time
            
            # Check loitering
            duration = current_time - history['start_time']
            if current_zone != "Public Area" and duration > self.loiter_threshold:
                threats.append(f"LOITERING ALERT: ID {track_id} in {current_zone} for {int(duration)}s")
                
        return threats

    def clean_history(self):
        # Remove old tracks
        current_time = time.time()
        to_remove = []
        for tid, data in self.track_history.items():
            if current_time - data['last_seen'] > self.cleanup_interval:
                to_remove.append(tid)
        for tid in to_remove:
            del self.track_history[tid]
