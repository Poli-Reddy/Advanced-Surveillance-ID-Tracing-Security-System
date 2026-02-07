import cv2
import numpy as np
import json
import os

class AccessController:
    def __init__(self, config_path='config.json'):
        self.zones = {}
        self.load_config(config_path)

    def load_config(self, config_path):
        if not os.path.exists(config_path):
            print(f"Warning: {config_path} not found. Using default zones.")
            return

        try:
            with open(config_path, 'r') as f:
                config = json.load(f)
                zones_list = config.get('access_control', {}).get('zones', [])
                for zone in zones_list:
                    self.zones[zone['id']] = {
                        "name": zone['name'],
                        "polygon": np.array(zone['polygon']),
                        "authorized_roles": zone.get('authorized_roles', [])
                    }
        except Exception as e:
            print(f"Error loading access control config: {e}")

    def check_access(self, person_box, frame_shape, identity):
        """
        Check if a person is in a restricted zone.
        person_box: (x1, y1, x2, y2)
        """
        if not self.zones:
            return "Public Area", []

        h, w = frame_shape[:2]
        
        # Calculate foot point (center bottom of bounding box)
        x1, y1, x2, y2 = person_box
        foot_x = (x1 + x2) / 2 / w
        foot_y = y2 / h
        
        alerts = []
        current_zone = "Public Area"
        
        for zone_id, zone_info in self.zones.items():
            poly = zone_info['polygon']
            
            # Use cv2.pointPolygonTest for complex polygons
            # Expected format for pointPolygonTest is (x, y) as floats in pixel space or normalized
            # Let's use normalized for consistency with config
            dist = cv2.pointPolygonTest(poly.astype(np.float32), (float(foot_x), float(foot_y)), False)
            
            if dist >= 0:
                current_zone = zone_info['name']
                
                # Production logic: check against authorized identities
                # In a real system, identities would have roles.
                # For this demo, we use "Admin" as a role keyword.
                if identity == "Unknown" or "Unknown" in identity:
                    alerts.append(f"UNAUTHORIZED ACCESS: Unknown person in {zone_info['name']}")
                elif "Admin" not in identity: 
                    alerts.append(f"UNAUTHORIZED ACCESS: {identity} in {zone_info['name']}")
                    
        return current_zone, alerts

    def draw_zones(self, frame):
        h, w = frame.shape[:2]
        overlay = frame.copy()
        
        for zone_id, zone_info in self.zones.items():
            poly = zone_info['polygon']
            # Convert to pixel coords
            pts = (poly * np.array([w, h])).astype(np.int32)
            pts = pts.reshape((-1, 1, 2))
            
            cv2.fillPoly(overlay, [pts], (0, 0, 255))
            
            # Label the zone
            moment = cv2.moments(pts)
            if moment["m00"] != 0:
                cx = int(moment["m10"] / moment["m00"])
                cy = int(moment["m01"] / moment["m00"])
                cv2.putText(frame, zone_info['name'], (cx - 40, cy), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            
        # Blend
        cv2.addWeighted(overlay, 0.3, frame, 0.7, 0, frame)
        return frame
