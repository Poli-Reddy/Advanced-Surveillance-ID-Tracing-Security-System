try:
    import face_recognition
    FACE_REC_AVAILABLE = True
except ImportError:
    FACE_REC_AVAILABLE = False
    print("Warning: face_recognition not found. Face Auth features disabled.")

import cv2
import os
import numpy as np
import json

class FaceAuthenticator:
    def __init__(self, config_path='config.json'):
        self.authorized_db_path = 'data/authorized_users.json'
        self.tolerance = 0.6
        self.known_face_encodings = []
        self.known_face_names = []
        self.load_config(config_path)
        if FACE_REC_AVAILABLE:
            self.load_authorized_users()

    def load_config(self, config_path):
        if not os.path.exists(config_path):
            return
        try:
            with open(config_path, 'r') as f:
                config = json.load(f)
                fr_config = config.get('face_recognition', {})
                self.authorized_db_path = fr_config.get('db_path', self.authorized_db_path)
                self.tolerance = fr_config.get('tolerance', 0.6)
        except Exception as e:
            print(f"Error loading face auth config: {e}")

    def load_authorized_users(self):
        if not FACE_REC_AVAILABLE:
            return

        if not os.path.exists(self.authorized_db_path):
            # Ensure directory exists
            os.makedirs(os.path.dirname(self.authorized_db_path), exist_ok=True)
            # Create dummy data for testing
            dummy_data = {
                "admin": {
                    "name": "Admin User",
                    "encoding": [] # Empty for now
                }
            }
            try:
                with open(self.authorized_db_path, 'w') as f:
                    json.dump(dummy_data, f)
                print(f"Created new authorized users DB at {self.authorized_db_path}")
            except Exception as e:
                print(f"Error creating DB: {e}")
            return

        try:
            with open(self.authorized_db_path, 'r') as f:
                data = json.load(f)
                
            self.known_face_encodings = []
            self.known_face_names = []
            
            for user_id, info in data.items():
                if info.get('encoding'):
                    self.known_face_encodings.append(np.array(info['encoding']))
                    self.known_face_names.append(info['name'])
        except Exception as e:
            print(f"Error loading authorized users: {e}")

    def register_user(self, name, image_path):
        if not FACE_REC_AVAILABLE:
            return False, "Face Recognition library not available."

        try:
            image = face_recognition.load_image_file(image_path)
            encodings = face_recognition.face_encodings(image)
        except Exception as e:
            return False, f"Error processing image: {e}"
        
        if not encodings:
            return False, "No face found in image."
            
        encoding = encodings[0].tolist()
        
        try:
            if os.path.exists(self.authorized_db_path):
                with open(self.authorized_db_path, 'r') as f:
                    data = json.load(f)
            else:
                data = {}
                
            user_id = name.lower().replace(" ", "_")
            data[user_id] = {
                "name": name,
                "encoding": encoding
            }
            
            with open(self.authorized_db_path, 'w') as f:
                json.dump(data, f)
        except Exception as e:
            return False, f"Error saving to DB: {e}"
            
        self.load_authorized_users()
        return True, f"User {name} registered successfully."

    def identify_face(self, face_image):
        """
        Identifies a face crop.
        Returns: name, confidence (distance)
        """
        if not FACE_REC_AVAILABLE:
            return "Unknown (No FaceLib)", 1.0

        try:
            # Convert BGR to RGB
            rgb_face = cv2.cvtColor(face_image, cv2.COLOR_BGR2RGB)
            
            # Fast detection in cropped person
            boxes = face_recognition.face_locations(rgb_face)
            if not boxes:
                # Try encoding the whole image if no face detected in crop
                boxes = [(0, face_image.shape[1], face_image.shape[0], 0)]
                
            encodings = face_recognition.face_encodings(rgb_face, boxes)
            
            if not encodings:
                return "Unknown", 1.0
                
            # Match against known
            matches = face_recognition.compare_faces(self.known_face_encodings, encodings[0], tolerance=self.tolerance)
            name = "Unknown"
            distance = 1.0
            
            face_distances = face_recognition.face_distance(self.known_face_encodings, encodings[0])
            
            if len(face_distances) > 0:
                best_match_index = np.argmin(face_distances)
                if matches[best_match_index]:
                    name = self.known_face_names[best_match_index]
                    distance = face_distances[best_match_index]
                    
            return name, distance
        except Exception as e:
            print(f"Error in identify_face: {e}")
            return "Error", 1.0
