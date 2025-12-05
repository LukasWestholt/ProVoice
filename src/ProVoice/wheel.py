import carla
import pygame
import sys
import time
import random

# === CONFIG ===
HOST = "127.0.0.1"
PORT = 2000
WHEEL_DEADZONE = 0.05
PEDAL_DEADZONE = 0.02
SAFE_MAP = "Town03"  # low VRAM safe map for 6GB GPU

# === WHEEL CONFIG (Logitech G29/G920) ===
# Axis mapping may vary depending on driver
AXIS_STEER = 0  # Wheel (Left/Right)
AXIS_THROTTLE = 2  # Accelerator Pedal
AXIS_BRAKE = 3  # Brake Pedal

# === INTERRUPTION CONFIG ===
INTERRUPT_MIN_DELAY = 10.0  # seconds
INTERRUPT_MAX_DELAY = 25.0  # seconds
BUTTON_CONTINUE = 0  # <<< CHANGE to the wheel button index you want to use


def clamp(value, min_value, max_value):
    return max(min_value, min(value, max_value))


def init_pygame():
    pygame.init()
    pygame.joystick.init()
    if pygame.joystick.get_count() == 0:
        print("No wheel detected. Make sure the wheel is connected.")
        sys.exit(1)
    js = pygame.joystick.Joystick(0)
    js.init()
    print(f"Detected wheel: {js.get_name()}")
    return js


# === CARLA CONNECT ===
def spawn_vehicle(world):
    blueprint_library = world.get_blueprint_library()
    vehicle_bp = blueprint_library.filter("model3")[0]  # Tesla Model 3
    spawn_points = world.get_map().get_spawn_points()
    vehicle = world.try_spawn_actor(vehicle_bp, spawn_points[0])
    if vehicle is None:
        raise RuntimeError("Failed to spawn vehicle")
    return vehicle


def next_interrupt_time(now: float) -> float:
    """Pick a random time in the future for the next interruption."""
    delay = random.uniform(INTERRUPT_MIN_DELAY, INTERRUPT_MAX_DELAY)
    return now + delay


# === MAIN CONTROL LOOP ===
def main():
    # Pygame (wheel)
    wheel = init_pygame()

    # Connect CARLA
    client = carla.Client(HOST, PORT)
    client.set_timeout(60.0)

    # Load a safe map to ensure window opens
    world = client.load_world(SAFE_MAP)
    settings = world.get_settings()
    settings.no_rendering_mode = False  # ensure window is visible
    world.apply_settings(settings)

    vehicle = spawn_vehicle(world)
    print("Vehicle spawned. Starting control...")

    control = carla.VehicleControl()

    # --- INTERRUPTION STATE ---
    interrupted = False
    now = time.time()
    next_interrupt_at = next_interrupt_time(now)

    try:
        while True:
            # Get events (this also pumps the event queue)
            events = pygame.event.get()

            # Optional: handle window close
            for event in events:
                if event.type == pygame.QUIT:
                    raise KeyboardInterrupt

            now = time.time()

            # Trigger an interruption when time is up
            if not interrupted and now >= next_interrupt_at:
                interrupted = True
                print("=== INTERRUPTION! Press the continue button on the wheel. ===")

            if interrupted:
                # Check if the player pressed the "continue" button
                for event in events:
                    if (
                        event.type == pygame.JOYBUTTONDOWN
                        and event.button == BUTTON_CONTINUE
                    ):
                        interrupted = False
                        next_interrupt_at = next_interrupt_time(now)
                        print("Continuing simulation...")
                        break

                # While interrupted: override controls (full brake, ignore inputs)
                control.throttle = 0.0
                control.brake = 1.0
                control.steer = 0.0
                control.hand_brake = False
                vehicle.apply_control(control)

                time.sleep(0.01)
                continue  # Skip reading wheel axes this loop

            # === NORMAL DRIVING (no interruption) ===

            # Steering
            steer = wheel.get_axis(AXIS_STEER)
            if abs(steer) < WHEEL_DEADZONE:
                steer = 0.0
            control.steer = clamp(steer, -1.0, 1.0)

            # Throttle (Logitech: 1.0 = no press, -1.0 = fully pressed)
            raw_throttle = wheel.get_axis(AXIS_THROTTLE)
            throttle = 1.0 - (raw_throttle + 1) / 2
            if throttle < PEDAL_DEADZONE:
                throttle = 0.0
            control.throttle = clamp(throttle, 0.0, 1.0)

            # Brake
            raw_brake = wheel.get_axis(AXIS_BRAKE)
            brake = 1.0 - (raw_brake + 1) / 2
            if brake < PEDAL_DEADZONE:
                brake = 0.0
            control.brake = clamp(brake, 0.0, 1.0)

            # Apply control
            vehicle.apply_control(control)

            time.sleep(0.01)

    except KeyboardInterrupt:
        print("Exiting...")

    finally:
        vehicle.apply_control(carla.VehicleControl(throttle=0, brake=1))
        vehicle.destroy()
        pygame.quit()


if __name__ == "__main__":
    main()
