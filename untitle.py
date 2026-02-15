

# Initialize TTS engine
engine = pyttsx3.init()
chatStr = ""

# GUI setup
root = tk.Tk()
root.title("JARVIS Assistant")
root.geometry("800x600")
root.configure(bg="black")

# Load and set full background image
bg_img = Image.open(r"C:/Users/ARYAN DEEP SINGH/Downloads/images.jpeg")
bg_img = bg_img.resize((800, 600), Image.LANCZOS)
bg_photo = ImageTk.PhotoImage(bg_img)

bg_label = tk.Label(root, image=bg_photo)
bg_label.place(x=0, y=0, relwidth=1, relheight=1)

# Canvas for waveform (smaller and centered)
canvas_width = 600
canvas_height = 80
canvas = tk.Canvas(root, width=canvas_width, height=canvas_height, bg="white", highlightthickness=0)
canvas.place(relx=0.5, rely=0.85, anchor=tk.CENTER)

def animate_wave():
    for _ in range(100):
        canvas.delete("wave")
        points = []
        for x in range(0, canvas_width, 10):
            y = canvas_height // 2 + np.sin(x * 0.05 + time.time() * 10) * 20
            points.append((x, y))
        for i in range(len(points) - 1):
            canvas.create_line(points[i][0], points[i][1], points[i+1][0], points[i+1][1],
                               fill="cyan", width=2, tags="wave")
        time.sleep(0.05)
