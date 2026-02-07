import sys
import os
from security.face_auth import FaceAuthenticator

def main():
    if len(sys.argv) < 3:
        print("Usage: python register_faces.py <Name> <PathToImage>")
        print("Example: python register_faces.py 'Alice Smith' data/alice.jpg")
        return

    name = sys.argv[1]
    image_path = sys.argv[2]
    
    if not os.path.exists(image_path):
        print(f"Error: Image file not found at {image_path}")
        return

    print(f"Registering {name}...")
    auth = FaceAuthenticator()
    success, message = auth.register_user(name, image_path)
    print(message)

if __name__ == "__main__":
    main()
