import os
import cv2
import mediapipe as mp
import requests
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

# ESP32 Base URL
ESP32_IP = "http://192.168.137.123"   # Change this to your ESP32 IP address

# Initialize MediaPipe Hands (new Tasks API)
MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hand_landmarker.task")
options = vision.HandLandmarkerOptions(
    base_options=mp_python.BaseOptions(model_asset_path=MODEL_PATH),
    running_mode=vision.RunningMode.IMAGE,
    num_hands=1,
)
hands = vision.HandLandmarker.create_from_options(options)

# Landmark indices (eski mp_hands.HandLandmark yerine)
THUMB_TIP, THUMB_IP = 4, 3
INDEX_FINGER_TIP, INDEX_FINGER_PIP = 8, 6
MIDDLE_FINGER_TIP, MIDDLE_FINGER_PIP = 12, 10
RING_FINGER_TIP, RING_FINGER_PIP = 16, 14
PINKY_TIP, PINKY_PIP = 20, 18

# El iskeleti bağlantıları (eski HAND_CONNECTIONS yerine)
HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]

# Eski mp_drawing.draw_landmarks yerine OpenCV ile çizim
def draw_landmarks(frame, landmarks):
    h, w = frame.shape[:2]
    points = [(int(p.x * w), int(p.y * h)) for p in landmarks]
    for a, b in HAND_CONNECTIONS:
        cv2.line(frame, points[a], points[b], (255, 255, 255), 2)
    for pt in points:
        cv2.circle(frame, pt, 4, (0, 255, 0), -1)

# Function to send hand gesture commands to ESP32
def control_led(endpoint):
   url = f"{ESP32_IP}/cart/{endpoint}"
   try:
       response = requests.get(url, timeout=1)
       print(f"Sent command: {endpoint}, ESP32 Response: {response.text}")
   except Exception as e:
       print(f"Failed to send command: {endpoint}, Error: {e}")

# Function to fetch commands from ESP32
def fetch_esp32_command():
   try:
       url = f"{ESP32_IP}/command"
       response = requests.get(url, timeout=1)
       return response.text.strip()
   except Exception as e:
       print(f"Error fetching command from ESP32: {e}")
       return None

# Function to detect the state of each finger
def count_fingers(hand_landmarks):
   lm = hand_landmarks  # artık direkt landmark listesi
   # Detect finger states (up or down)
   thumb_up = lm[THUMB_TIP].x < lm[THUMB_IP].x
   index_up = lm[INDEX_FINGER_TIP].y < lm[INDEX_FINGER_PIP].y
   middle_up = lm[MIDDLE_FINGER_TIP].y < lm[MIDDLE_FINGER_PIP].y
   ring_up = lm[RING_FINGER_TIP].y < lm[RING_FINGER_PIP].y
   pinky_up = lm[PINKY_TIP].y < lm[PINKY_PIP].y
   # Combine finger statuses into a list
   finger_status = [thumb_up, index_up, middle_up, ring_up, pinky_up]
   # Send control commands to ESP32 for each finger
   control_led("add" if thumb_up else "remove")
   control_led("index/on" if index_up else "index/off")
   control_led("middle/on" if middle_up else "middle/off")
   # Check if all fingers are down
   if not any(finger_status):
       print("All fingers are down")  # Message when all fingers are down
       control_led("all/down")  # Example action when all fingers are down
   return finger_status

# Initialize VideoCapture
cap = cv2.VideoCapture(1)   # görüntü gelmezse 0 deneyin
while cap.isOpened():
   ret, frame = cap.read()
   if not ret:
       break
   frame = cv2.flip(frame, 1)
   frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
   # Detect hand landmarks
   mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
   results = hands.detect(mp_image)
   if results.hand_landmarks:
       for hand_landmarks in results.hand_landmarks:
           draw_landmarks(frame, hand_landmarks)
           fingers = count_fingers(hand_landmarks)
   # Fetch and display command from ESP32
   esp32_command = fetch_esp32_command()
   if esp32_command:
       cv2.putText(frame, f"ESP32 Command: {esp32_command}", (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
   cv2.imshow('Hand Gesture Recognition', frame)
   if cv2.waitKey(5) & 0xFF == 27:  # Exit on pressing 'Esc'
       break
cap.release()
hands.close()
cv2.destroyAllWindows()