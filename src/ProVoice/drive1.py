# file: scripts/carla_wasd_or_joystick_controller_win.py
"""
Windows console WASD + Joystick controller for CARLA 0.10.0
"""

import os
import sys
import time
import math
import ctypes

try:
    import carla
except ImportError:
    print("[ERROR] Cannot import CARLA. Put the PythonAPI egg in PYTHONPATH.")
    sys.exit(1)

# Try to import inputs for joystick support
try:
    from inputs import get_gamepad, devices
    HAS_JOYSTICK_LIB = True
except ImportError:
    HAS_JOYSTICK_LIB = False
    print("[WARN] inputs library not found. Only WASD control is available.")

# --------------
# Configuration
# --------------
MAP_SELECTION = "default"
BASE_THROTTLE = 0.40
BOOST_MULTIPLIER = 1.8
STEER_STEP = 0.04
STEER_DECAY = 0.15
TARGET_FPS = 30

DRIVER_OFFSET_X = 0.25
DRIVER_OFFSET_Y = -0.33
DRIVER_OFFSET_Z = 1.21
CAMERA_PITCH = -2.0

CAMERA_SMOOTH_POS = 0.55
CAMERA_SMOOTH_YAW = 0.85

ENABLE_SYNC_MODE = True

VK_SHIFT = 0x10
VK_SPACE = 0x20
VK_ESCAPE = 0x1B

# ----------
# Utilities
# ----------

def is_windows():
    return os.name == "nt"

def key_down(vk):
    return (ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000) != 0

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def load_world(client, selection):
    s = (selection or "").strip().lower()
    if s == "mine_01":
        print("[INFO] Loading map: Mine_01 ...")
        return client.load_world("Mine_01")
    else:
        world = client.get_world()
        print("[INFO] Using current map: " + world.get_map().name)
        return world

def get_spawn_points(world):
    return world.get_map().get_spawn_points()

def spawn_vehicle(world, spawn_points):
    bp_lib = world.get_blueprint_library()
    bp = bp_lib.find("vehicle.dodge.charger_2020")
    if bp.has_attribute("color"):
        bp.set_attribute("color", bp.get_attribute("color").recommended_values[0])
    if not spawn_points:
        raise RuntimeError("No spawn points available")
    vehicle = world.spawn_actor(bp, spawn_points[0])
    vehicle.set_autopilot(False)
    print("[INFO] Spawned 'vehicle.dodge.charger_2020'")
    return vehicle

def nearest_spawn_index(vehicle, spawn_points):
    vloc = vehicle.get_location()
    best_i = 0
    best_d2 = 1e30
    for i, t in enumerate(spawn_points):
        dx = t.location.x - vloc.x
        dy = t.location.y - vloc.y
        dz = t.location.z - vloc.z
        d2 = dx*dx + dy*dy + dz*dz
        if d2 < best_d2:
            best_d2 = d2
            best_i = i
    return best_i

def reset_to_nearest_spawn(vehicle, spawn_points):
    try:
        i = nearest_spawn_index(vehicle, spawn_points)
        target = spawn_points[i]
        vehicle.set_transform(target)
        try:
            vehicle.set_target_velocity(carla.Vector3D(0.0,0.0,0.0))
            vehicle.set_target_angular_velocity(carla.Vector3D(0.0,0.0,0.0))
        except:
            pass
        vehicle.apply_control(carla.VehicleControl(throttle=0.0, brake=1.0, steer=0.0, reverse=False))
        print(f"[INFO] Reset to nearest spawn (#{i})")
    except Exception as e:
        print("[WARN] Reset failed:", e)

# Camera smoothing
CAM_SMX = CAM_SMY = CAM_SMZ = CAM_SMYAW = None

def update_spectator(world, vehicle):
    global CAM_SMX, CAM_SMY, CAM_SMZ, CAM_SMYAW
    sp = world.get_spectator()
    tf = vehicle.get_transform()
    loc, rot = tf.location, tf.rotation
    yaw_rad = math.radians(rot.yaw)
    cos_y = math.cos(yaw_rad)
    sin_y = math.sin(yaw_rad)

    tx = loc.x + DRIVER_OFFSET_X * cos_y - DRIVER_OFFSET_Y * sin_y
    ty = loc.y + DRIVER_OFFSET_X * sin_y + DRIVER_OFFSET_Y * cos_y
    tz = loc.z + DRIVER_OFFSET_Z
    tyaw = rot.yaw

    if CAM_SMX is None:
        CAM_SMX, CAM_SMY, CAM_SMZ, CAM_SMYAW = tx, ty, tz, tyaw
    else:
        CAM_SMX += CAMERA_SMOOTH_POS * (tx - CAM_SMX)
        CAM_SMY += CAMERA_SMOOTH_POS * (ty - CAM_SMY)
        CAM_SMZ += CAMERA_SMOOTH_POS * (tz - CAM_SMZ)
        dyaw = tyaw - CAM_SMYAW
        CAM_SMYAW += CAMERA_SMOOTH_YAW * dyaw

    sp.set_transform(carla.Transform(carla.Location(CAM_SMX, CAM_SMY, CAM_SMZ),
                                     carla.Rotation(CAMERA_PITCH, CAM_SMYAW, 0.0)))

# ----------------
# Main
# ----------------

def main():
    if not is_windows():
        print("[ERROR] Windows only.")
        return

    print("\n=== CARLA Console WASD + Joystick Controller ===")
    print("Controls: WASD keys or joystick. Boost: SHIFT / Button, Reset: R / Button, Quit: Q/ESC / Button")

    client = carla.Client("127.0.0.1", 2000)
    client.set_timeout(5.0)
    world = load_world(client, MAP_SELECTION)
    original_settings = world.get_settings()

    if ENABLE_SYNC_MODE:
        settings = world.get_settings()
        settings.synchronous_mode = True
        settings.fixed_delta_seconds = 1.0 / TARGET_FPS
        world.apply_settings(settings)

    spawn_points = get_spawn_points(world)
    vehicle = spawn_vehicle(world, spawn_points)
    update_spectator(world, vehicle)

    steer = 0.0
    r_prev = False

    # Detect joystick
    use_joystick = HAS_JOYSTICK_LIB and len(devices.gamepads) > 0
    if use_joystick:
        print("[INFO] Joystick detected, using joystick control.")
    else:
        print("[INFO] No joystick detected, falling back to WASD keys.")

    try:
        running = True
        while running:
            # Read joystick events if available
            forward = reverse = left = right = brake = boost = reset_btn = False
            exit_btn = False

            if use_joystick:
                events = get_gamepad()
                for e in events:
                    if e.ev_type == "Absolute":
                        if e.code == "ABS_X":  # Steering axis
                            steer = clamp(e.state / 32768.0, -1.0, 1.0)
                        elif e.code == "ABS_RZ":  # Throttle
                            forward = e.state / 255.0
                        elif e.code == "ABS_Z":  # Brake
                            brake = e.state / 255.0
                    elif e.ev_type == "Key":
                        if e.code == "BTN_SOUTH":  # e.g., A button
                            boost = e.state
                        if e.code == "BTN_NORTH":  # e.g., X button
                            reset_btn = e.state
                        if e.code == "BTN_START":
                            exit_btn = e.state
            else:
                # WASD keyboard
                if key_down(VK_ESCAPE) or key_down(ord('Q')):
                    break
                forward = key_down(ord('W'))
                reverse = key_down(ord('S'))
                left = key_down(ord('A'))
                right = key_down(ord('D'))
                brake = key_down(VK_SPACE)
                boost = key_down(VK_SHIFT)
                reset_btn = key_down(ord('R'))

            # Steering for WASD
            if not use_joystick:
                if left and not right:
                    steer -= STEER_STEP
                elif right and not left:
                    steer += STEER_STEP
                else:
                    steer *= (1.0 - STEER_DECAY)
                    if abs(steer) < 1e-3:
                        steer = 0.0
                steer = clamp(steer, -1.0, 1.0)

            # Reset
            if reset_btn and not r_prev:
                steer = 0.0
                reset_to_nearest_spawn(vehicle, spawn_points)
            r_prev = reset_btn

            # Vehicle control
            ctrl = carla.VehicleControl()
            if brake and not use_joystick:
                ctrl.brake = 1.0
                ctrl.throttle = 0.0
                ctrl.reverse = False
            else:
                base = BASE_THROTTLE
                rev = reverse and not forward
                if boost:
                    base *= BOOST_MULTIPLIER
                ctrl.throttle = clamp(base, 0.0, 1.0) if forward or use_joystick else 0.0
                ctrl.brake = clamp(brake, 0.0, 1.0) if use_joystick else 0.0
                ctrl.reverse = rev
            ctrl.steer = steer

            vehicle.apply_control(ctrl)
            update_spectator(world, vehicle)

            if ENABLE_SYNC_MODE:
                world.tick()
            else:
                world.wait_for_tick()
                time.sleep(1.0 / TARGET_FPS)

    except KeyboardInterrupt:
        print("[INFO] Interrupted by user.")
    finally:
        if ENABLE_SYNC_MODE:
            try:
                world.apply_settings(original_settings)
            except Exception:
                pass
        if vehicle is not None:
            try:
                vehicle.set_autopilot(False)
            except:
                pass
            try:
                vehicle.destroy()
                print("[INFO] Vehicle destroyed.")
            except Exception as e:
                print("[WARN] Could not destroy vehicle:", e)
        print("[INFO] Done.")


if __name__ == "__main__":
    main()
