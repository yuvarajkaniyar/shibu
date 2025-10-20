import tkinter as tk
from tkinter import messagebox, simpledialog
import csv
from typing import List, Dict

# --- Configuration (MUST match the CSV file) ---
OLED_WIDTH = 128
OLED_HEIGHT = 64
CELL_SIZE = 8  # Size of each pixel square in the GUI (e.g., 8x8 pixels)
FILE_NAME = '27_human_emotions_oled_data.csv'

# --- Global Data Storage ---
EMOTION_DATA: List[Dict[str, str]] = []
# The map is stored as a list of lists of integers (0 or 1)
CURRENT_PIXEL_MAP: List[List[int]] = []  
CURRENT_EMOTION_INDEX: int = 0
CANVAS: tk.Canvas
EMOTION_LABEL: tk.Label

# Undo Stack: Stores copies of the pixel map history
UNDO_STACK: List[List[List[int]]] = []
MAX_UNDO_STEPS = 10  

# Pen/Brush Size
PEN_SIZE = 1 # 1x1 pixel is the default

# --- Utility Functions ---

def load_data():
    """Reads the emotion data from the CSV file."""
    global EMOTION_DATA
    try:
        with open(FILE_NAME, 'r', newline='') as csvfile:
            reader = csv.DictReader(csvfile)
            EMOTION_DATA = list(reader)
        if not EMOTION_DATA:
            raise ValueError("CSV file is empty or missing headers.")
    except FileNotFoundError:
        messagebox.showerror("Error", f"File '{FILE_NAME}' not found. Please run the generation script first.")
        EMOTION_DATA = []
    except Exception as e:
        messagebox.showerror("Error", f"Failed to load CSV data: {e}")
        EMOTION_DATA = []

def save_data():
    """Writes all emotion data back to the CSV file and updates the current emotion."""
    if not EMOTION_DATA: return

    # 1. Update the CURRENT_EMOTION's data string with the edited map
    pixel_string = "".join("".join(map(str, row)) for row in CURRENT_PIXEL_MAP)
    EMOTION_DATA[CURRENT_EMOTION_INDEX]['Pixel_Data_String'] = pixel_string

    # 2. Save the entire list of dicts back to CSV
    fieldnames = ['Emotion_ID', 'Emotion_Name', 'Display_Width', 'Display_Height', 'Pixel_Data_String']
    try:
        with open(FILE_NAME, 'w', newline='') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(EMOTION_DATA)
    except Exception as e:
        messagebox.showerror("Error", f"Error saving data: {e}")

def pixel_string_to_map(pixel_string: str) -> List[List[int]]:
    """
    Converts the pixel string to a 128x64 list of lists (map),
    safely handling potentially short or corrupt strings by padding with '0'.
    """
    total_expected_pixels = OLED_WIDTH * OLED_HEIGHT
    
    # Pad the string with '0's if it's too short (prevents IndexError)
    if len(pixel_string) < total_expected_pixels:
        pixel_string = pixel_string.ljust(total_expected_pixels, '0')
        
    pixel_map = []
    for row in range(OLED_HEIGHT):
        start = row * OLED_WIDTH
        end = start + OLED_WIDTH
        
        # Ensure we only use data up to the expected width for the row
        row_string = pixel_string[start:end]
        
        # Convert '0'/'1' characters to integers 0/1
        pixel_map.append([int(p) for p in row_string])
        
    return pixel_map

# --- Drawing/Undo Functions ---

def push_to_undo_stack():
    """Saves the current state of the pixel map to the undo stack."""
    global UNDO_STACK
    
    # Create a deep copy of the current map
    new_state = [row[:] for row in CURRENT_PIXEL_MAP]
    UNDO_STACK.append(new_state)
    
    # Trim the stack to the max size
    if len(UNDO_STACK) > MAX_UNDO_STEPS:
        UNDO_STACK.pop(0)

def clear_all():
    """Sets all pixels to 0 (OFF)."""
    if not EMOTION_DATA: return
    if not messagebox.askyesno("Confirm Clear", "Are you sure you want to clear the entire canvas for this emotion?"):
        return

    push_to_undo_stack()
    
    # Clear the current map
    for y in range(OLED_HEIGHT):
        for x in range(OLED_WIDTH):
            CURRENT_PIXEL_MAP[y][x] = 0
            
    draw_grid()
    save_data()
    messagebox.showinfo("Cleared", "Canvas has been cleared. Changes saved automatically.")

def undo_last_action():
    """Restores the previous state from the undo stack."""
    global CURRENT_PIXEL_MAP, UNDO_STACK
    
    if len(UNDO_STACK) < 2:
        messagebox.showinfo("Undo", "No previous action to undo.")
        return
        
    # Discard the current state (the one we want to undo)
    UNDO_STACK.pop()
    
    # Load the previous state from the stack
    previous_state = UNDO_STACK[-1]  
    
    # Update the current map
    CURRENT_PIXEL_MAP = [row[:] for row in previous_state]

    draw_grid()
    save_data()


def increase_pen_size():
    """Opens a dialog to change the pen/brush size."""
    global PEN_SIZE
    
    new_size = simpledialog.askinteger(
        "Set Pen Size", 
        f"Enter new pen size (1 to 5):", 
        parent=CANVAS, 
        initialvalue=PEN_SIZE, 
        minvalue=1, 
        maxvalue=5
    )
    
    if new_size is not None:
        PEN_SIZE = new_size
        messagebox.showinfo("Pen Size", f"Pen size set to {PEN_SIZE}x{PEN_SIZE}.")

# --- GUI Drawing and Interaction Functions ---

def draw_grid():
    """Draws the 128x64 grid on the Tkinter canvas."""
    CANVAS.delete("all")
    
    # Check if the map is valid before trying to draw
    if not CURRENT_PIXEL_MAP or len(CURRENT_PIXEL_MAP) != OLED_HEIGHT:
        return

    for y in range(OLED_HEIGHT):
        # We rely on pixel_string_to_map ensuring each row has OLED_WIDTH elements
        row = CURRENT_PIXEL_MAP[y] 
        if len(row) != OLED_WIDTH:
            # Handle corrupted row data by skipping or drawing a different color
            # For simplicity and correctness, we rely on the parser to fix this
            continue 

        for x in range(OLED_WIDTH):
            color = 'black' if row[x] == 1 else 'white'
            CANVAS.create_rectangle(
                x * CELL_SIZE, y * CELL_SIZE,
                (x + 1) * CELL_SIZE, (y + 1) * CELL_SIZE,
                fill=color, outline='gray', tags=f"pixel_{x}_{y}"
            )

def toggle_pixel_area(event):
    """Handles mouse click to toggle a pixel area based on PEN_SIZE."""
    if not EMOTION_DATA: return

    # Save current state before modifying the map
    push_to_undo_stack() 

    # Calculate which pixel (x, y) was clicked
    center_x = event.x // CELL_SIZE
    center_y = event.y // CELL_SIZE
    
    # Calculate the size of the drawing area (PEN_SIZE is the radius-like offset)
    offset = PEN_SIZE // 2
    
    # Determine the ON/OFF state of the center pixel to know what to draw/erase
    # We must ensure the center_y and center_x are within bounds before accessing
    if not (0 <= center_y < OLED_HEIGHT and 0 <= center_x < OLED_WIDTH):
        return # Click was outside the canvas bounds
        
    target_state = 1 - CURRENT_PIXEL_MAP[center_y][center_x] 
    
    # Iterate over the area defined by PEN_SIZE
    for y in range(center_y - offset, center_y + PEN_SIZE - offset):
        for x in range(center_x - offset, center_x + PEN_SIZE - offset):
            # Check bounds to ensure we don't draw outside the 128x64 grid
            if 0 <= x < OLED_WIDTH and 0 <= y < OLED_HEIGHT:
                CURRENT_PIXEL_MAP[y][x] = target_state
                
                # Update the canvas drawing for the modified pixel
                color = 'black' if target_state == 1 else 'white'
                CANVAS.itemconfig(
                    f"pixel_{x}_{y}", 
                    fill=color, 
                    outline='gray'
                )
    
    # Automatically save after drawing/erasing action
    save_data()

def update_display():
    """Updates the GUI to show the currently selected emotion's data."""
    if not EMOTION_DATA: return
    global CURRENT_PIXEL_MAP, UNDO_STACK, PEN_SIZE

    # Save the pixel data of the emotion we are leaving
    save_data()

    emotion = EMOTION_DATA[CURRENT_EMOTION_INDEX]
    EMOTION_LABEL.config(text=f"Editing: {emotion['Emotion_Name']} ({CURRENT_EMOTION_INDEX + 1}/{len(EMOTION_DATA)}) | Pen Size: {PEN_SIZE}x{PEN_SIZE}")

    # Convert the emotion's pixel string data to a 2D list for editing
    # The fix is mainly here, ensuring the map is always 128x64
    CURRENT_PIXEL_MAP = pixel_string_to_map(emotion['Pixel_Data_String'])

    # Reset UNDO stack for the new emotion, pushing the initial state
    UNDO_STACK = []  
    push_to_undo_stack()  
    
    draw_grid()

def next_emotion():
    """Switches to the next emotion in the list."""
    global CURRENT_EMOTION_INDEX
    if not EMOTION_DATA: return

    CURRENT_EMOTION_INDEX = (CURRENT_EMOTION_INDEX + 1) % len(EMOTION_DATA)
    update_display()

def prev_emotion():
    """Switches to the previous emotion in the list."""
    global CURRENT_EMOTION_INDEX
    if not EMOTION_DATA: return

    CURRENT_EMOTION_INDEX = (CURRENT_EMOTION_INDEX - 1) % len(EMOTION_DATA)
    update_display()

# --- Main GUI Setup ---

def setup_gui():
    """Initializes the Tkinter window and widgets."""
    global CANVAS, EMOTION_LABEL
    root = tk.Tk()
    root.title("128x64 OLED Emotion Pixel Editor")

    # The canvas size is 128 cells * 8 pixels/cell = 1024 pixels
    canvas_width = OLED_WIDTH * CELL_SIZE
    canvas_height = OLED_HEIGHT * CELL_SIZE

    # --- Control Frame (Top) ---
    control_frame = tk.Frame(root)
    control_frame.pack(pady=10)

    # Label to show current emotion
    EMOTION_LABEL = tk.Label(control_frame, text="Load Data to Begin...", font=('Arial', 14, 'bold'))
    EMOTION_LABEL.pack(side=tk.LEFT, padx=10)

    # --- Button Frame (Below Control Frame) ---
    button_frame = tk.Frame(root)
    button_frame.pack(pady=5)
    
    # Navigation Buttons
    tk.Button(button_frame, text="< Prev", command=prev_emotion).pack(side=tk.LEFT, padx=5)
    tk.Button(button_frame, text="Next >", command=next_emotion).pack(side=tk.LEFT, padx=5)
    
    # Editing Buttons
    tk.Button(button_frame, text="SAVE", command=save_data, bg='green', fg='white').pack(side=tk.LEFT, padx=20)
    tk.Button(button_frame, text="Undo", command=undo_last_action).pack(side=tk.LEFT, padx=5)
    tk.Button(button_frame, text="Clear All", command=clear_all, bg='red', fg='white').pack(side=tk.LEFT, padx=5)
    tk.Button(button_frame, text="Pen Size", command=increase_pen_size).pack(side=tk.LEFT, padx=5)
    
    # Instruction Label
    tk.Label(root, text="Click on the grid to draw/erase. Pen size is currently 1x1.").pack(pady=5)

    # --- Canvas (The 128x64 Display Simulation) ---
    CANVAS = tk.Canvas(root, width=canvas_width, height=canvas_height, bg='white', borderwidth=2, relief="sunken")
    CANVAS.pack()
    
    # Bind the mouse click event to the toggle function
    CANVAS.bind("<Button-1>", toggle_pixel_area)

    # --- Initialize ---
    load_data()
    if EMOTION_DATA:
        update_display() # This loads the first emotion and sets up the undo stack

    root.mainloop()

# --- Execution ---
if __name__ == "__main__":
    setup_gui()