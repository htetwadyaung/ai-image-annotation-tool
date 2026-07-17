import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import os
from app import clean_dataset  # app.py ထဲက Function ကို လှမ်းခေါ်ခြင်း

class AnnotationReviewerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("AI Annotation Reviewer Tool")
        self.root.geometry("700x580")
        self.root.configure(bg="#1e293b")  # Modern Deep Dark Navy Blue

        # Flat Theme Style Setting
        self.style = ttk.Style()
        self.style.theme_use("clam")
        
        # Variables
        self.input_dir = tk.StringVar()
        self.output_dir = tk.StringVar()

        self.create_widgets()

    def create_widgets(self):
        # Header Section
        header_frame = tk.Frame(self.root, bg="#0f172a", height=80)
        header_frame.pack(fill="x", side="top")
        header_frame.pack_propagate(False)

        title_lbl = tk.Label(
            header_frame, 
            text="⚡ AI DATASET CURATION & REVIEW TOOL", 
            font=("Segoe UI", 16, "bold"), 
            fg="#f8fafc", 
            bg="#0f172a"
        )
        title_lbl.pack(pady=22)

        # Main Layout Container
        main_frame = tk.Frame(self.root, bg="#1e293b")
        main_frame.pack(padx=30, pady=20, fill="both", expand=True)

        # Custom Styling Configuration for Input Fields & Buttons
        entry_config = {"font": ("Segoe UI", 10), "bg": "#334155", "fg": "#f8fafc", "insertbackground": "white", "bd": 0, "relief": "flat"}
        btn_config = {"font": ("Segoe UI", 9, "bold"), "fg": "#f8fafc", "bd": 0, "relief": "flat", "cursor": "hand2", "activebackground": "#475569", "activeforeground": "white"}

        # ---------------- INPUT DIRECTORY ----------------
        tk.Label(main_frame, text="Dataset Labels Folder (YOLO .txt Format)", fg="#cbd5e1", bg="#1e293b", font=("Segoe UI", 10, "bold")).grid(row=0, column=0, sticky="w", pady=(0, 5))
        
        in_frame = tk.Frame(main_frame, bg="#334155", bd=2)
        in_frame.grid(row=1, column=0, columnspan=2, sticky="we", pady=(0, 15))
        main_frame.grid_columnconfigure(0, weight=1)

        self.in_entry = tk.Entry(in_frame, textvariable=self.input_dir, **entry_config)
        self.in_entry.pack(side="left", fill="x", expand=True, padx=8, pady=8)
        
        in_btn = tk.Button(in_frame, text=" Browse Folder ", command=self.browse_input, bg="#475569", **btn_config)
        in_btn.pack(side="right", padx=5, pady=5)

        # ---------------- OUTPUT DIRECTORY ----------------
        tk.Label(main_frame, text="Output Folder for Clean Dataset", fg="#cbd5e1", bg="#1e293b", font=("Segoe UI", 10, "bold")).grid(row=2, column=0, sticky="w", pady=(0, 5))
        
        out_frame = tk.Frame(main_frame, bg="#334155", bd=2)
        out_frame.grid(row=3, column=0, columnspan=2, sticky="we", pady=(0, 20))

        self.out_entry = tk.Entry(out_frame, textvariable=self.output_dir, **entry_config)
        self.out_entry.pack(side="left", fill="x", expand=True, padx=8, pady=8)
        
        out_btn = tk.Button(out_frame, text=" Browse Folder ", command=self.browse_output, bg="#475569", **btn_config)
        out_btn.pack(side="right", padx=5, pady=5)

        # ---------------- ACTION BUTTON ----------------
        run_btn = tk.Button(
            main_frame, 
            text="🚀 START AUTOMATED REVIEW & CURATION", 
            command=self.process_dataset, 
            bg="#10b981",  # Vibrant Modern Emerald Green
            fg="white", 
            font=("Segoe UI", 11, "bold"), 
            bd=0, 
            relief="flat",
            activebackground="#059669",
            activeforeground="white",
            cursor="hand2",
            height=2
        )
        run_btn.grid(row=4, column=0, columnspan=2, pady=(0, 20), sticky="we")

        # ---------------- LOG REPORT BOX ----------------
        tk.Label(main_frame, text="Execution Report Log", fg="#cbd5e1", bg="#1e293b", font=("Segoe UI", 10, "bold")).grid(row=5, column=0, sticky="w", pady=(0, 5))
        
        log_container = tk.Frame(main_frame, bg="#0f172a", bd=1)
        log_container.grid(row=6, column=0, columnspan=2, sticky="nsew")
        main_frame.grid_rowconfigure(6, weight=1)

        # Scrollbar Area
        scrollbar = tk.Scrollbar(log_container)
        scrollbar.pack(side="right", fill="y")

        self.log_box = tk.Text(
            log_container, 
            font=("Consolas", 10), 
            bg="#0f172a", 
            fg="#38bdf8",  # Cyber Neon Cyan Text
            bd=0, 
            relief="flat",
            yscrollcommand=scrollbar.set,
            padx=10,
            pady=10
        )
        self.log_box.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.log_box.yview)

    def browse_input(self):
        folder = filedialog.askdirectory()
        if folder:
            self.input_dir.set(folder)

    def browse_output(self):
        folder = filedialog.askdirectory()
        if folder:
            self.output_dir.set(folder)

    def process_dataset(self):
        in_dir = self.input_dir.get()
        out_dir = self.output_dir.get()

        if not in_dir or not out_dir:
            messagebox.showwarning("System Warning", "Please configure both input and output paths before execution.")
            return

        self.log_box.delete("1.0", tk.END)
        self.log_box.insert(tk.END, "[INFO] Initializing annotation integrity scans... Please wait...\n\n")
        self.root.update()

        try:
            report = clean_dataset(in_dir, out_dir)
            
            self.log_box.insert(tk.END, f"==================================================\n")
            self.log_box.insert(tk.END, f"                  PROCESS COMPLETED               \n")
            self.log_box.insert(tk.END, f"==================================================\n")
            self.log_box.insert(tk.END, f"• Total Files Scanned   : {report['total']}\n")
            self.log_box.insert(tk.END, f"• Clean Files (Passed)  : {report['clean']}\n")
            self.log_box.insert(tk.END, f"• Anomalous Files Fixed : {report['corrupted']}\n\n")

            if report["corrupted"] > 0:
                self.log_box.insert(tk.END, "[DETECTION LOGS - ANOMALIES FOUND]\n")
                for file, errors in report["details"].items():
                    self.log_box.insert(tk.END, f" 📁 File: {file}\n")
                    for err in errors:
                        self.log_box.insert(tk.END, f"   └── ❌ {err}\n")
            else:
                self.log_box.insert(tk.END, "[SUCCESS] Perfect dataset! No bounding box or label anomalies detected.")

            messagebox.showinfo("Success", "Dataset curation and automated fix finished successfully!")
        except Exception as e:
            messagebox.showerror("System Error", f"An unexpected error occurred: {str(e)}")

if __name__ == "__main__":
    root = tk.Tk()
    app = AnnotationReviewerApp(root)
    root.mainloop()