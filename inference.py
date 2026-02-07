import cv2
import torch
import numpy as np
import json
import os
import time
from ultralytics import YOLO
from security.face_auth import FaceAuthenticator
from security.access_control import AccessController
from security.threat_logic import ThreatDetector
from data.logger import SecurityLogger

class SecuritySystem:
    def __init__(self, config_path='config.json'):
        self.config = self.load_config(config_path)
        
        # Modules
        self.logger = SecurityLogger(self.config['system']['log_dir'])
        self.face_auth = FaceAuthenticator(config_path)
        self.access_ctrl = AccessController(config_path)
        self.threat_detect = ThreatDetector(config_path)
        
        # Model
        print(f"Loading YOLOv8 model: {self.config['system']['model_path']}...")
        self.model = YOLO(self.config['system']['model_path'])
        
        # Runtime settings
        self.process_every_n = self.config['face_recognition'].get('process_every_n_frames', 5)
        self.frame_count = 0
        self.track_identities = {} # track_id -> name (cached to avoid redundant FR)

    def load_config(self, config_path):
        default_config = {
            "system": {"video_source": 0, "model_path": "yolov8n.pt", "log_dir": "data/logs"},
            "face_recognition": {"process_every_n_frames": 5}
        }
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading config: {e}. Using defaults.")
        return default_config

    def run(self):
        source = self.config['system']['video_source']
        cap = cv2.VideoCapture(source)
        
        if not cap.isOpened():
            print(f"CRITICAL: Could not open video source {source}")
            return

        print("System Armed. Running...")
        
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                self.frame_count += 1
                h, w = frame.shape[:2]
                annotated_frame = frame.copy()
                
                # 1. Access Control Zones Draw
                annotated_frame = self.access_ctrl.draw_zones(annotated_frame)
                
                # 2. YOLOv8 Tracking
                # We use classes=[0] to detect only persons
                results = self.model.track(frame, persist=True, verbose=False, classes=[0])
                
                if results and results[0].boxes:
                    boxes = results[0].boxes.xyxy.cpu().numpy()
                    ids = results[0].boxes.id.cpu().numpy() if results[0].boxes.id is not None else []
                    
                    for i, box in enumerate(boxes):
                        x1, y1, x2, y2 = map(int, box)
                        track_id = int(ids[i]) if len(ids) > i else -1
                        
                        # Optimization: Only run face recognition every N frames OR if ID is new
                        name = self.track_identities.get(track_id, "Unknown")
                        
                        if (self.frame_count % self.process_every_n == 0) or (track_id not in self.track_identities):
                            person_crop = frame[max(0, y1):min(h, y2), max(0, x1):min(w, x2)]
                            if person_crop.size > 0:
                                name, _ = self.face_auth.identify_face(person_crop)
                                self.track_identities[track_id] = name
                        
                        # 3. Security Check
                        zone, alerts = self.access_ctrl.check_access((x1, y1, x2, y2), frame.shape, name)
                        threats = self.threat_detect.detect_threats(track_id, zone)
                        
                        all_alerts = alerts + threats
                        
                        # 4. Logging & Visualization
                        status_color = (0, 255, 0) # Safe
                        
                        if all_alerts:
                            status_color = (0, 0, 255) # Violation
                            for alert in all_alerts:
                                self.logger.log_event("ALERT", track_id, name, zone, alert)
                        elif name == "Unknown" or "No FaceLib" in name:
                            status_color = (0, 165, 255) # Warning

                        # Draw box and labels
                        cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), status_color, 2)
                        cv2.putText(annotated_frame, f"ID:{track_id} {name}", (x1, y1 - 10), 
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, status_color, 2)
                        cv2.putText(annotated_frame, f"Z: {zone}", (x1, y2 + 20), 
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
                
                # Global cleanup
                if self.frame_count % 100 == 0:
                    self.threat_detect.clean_history()

                cv2.imshow("Security System", annotated_frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
        finally:
            self.logger.save_traces()
            cap.release()
            cv2.destroyAllWindows()
            print("System De-armed. Logs saved.")

if __name__ == "__main__":
    system = SecuritySystem()
    system.run()
