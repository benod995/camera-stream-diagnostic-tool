"""Tool that checks camera URLs using FFmpeg, saves a screenshot when video is available, and records errors when a check fails."""

import ttkbootstrap as ui  #Create and style the window and button.
from tkinter import filedialog, messagebox, PhotoImage  #Choose a CSV file and show error messages.
import os  #Open the Results folder in Windows File Explorer.
import sys  #Locate the packaged application and its bundled FFmpeg.
import csv  #Read camera names and URLs from the CSV file.
import subprocess  #Run FFmpeg and collect its output.
from pathlib import Path  #For working with files and folders.
from urllib.parse import urlsplit  #For splitting URLs into parts.

#Camera checks: read the CSV, capture frames and save reports.
def check_cameras(csv_file, results_folder, ffmpeg="ffmpeg"):
    results_folder = Path(results_folder)
    results_folder.mkdir(exist_ok=True)

    #Read and check each camera directly from the CSV file.
    with Path(csv_file).open(newline="", encoding="utf-8-sig") as camera_file:
        for row in csv.DictReader(camera_file):
            name = row["name"]
            url = row["url"]
            screenshot = results_folder / (name + ".jpg")
            report = results_folder / (name + "_result.txt")
            error_file = results_folder / (name + "_error.txt")

            #Delete the previous screenshot and error log before checking this camera again.
            error_file.unlink(missing_ok=True)
            screenshot.unlink(missing_ok=True)

            #Start with no error details or protocol warning for this camera.
            details = ""
            protocol_note = ""
            print("Checking:", name, flush=True)
            try:
                #Warn if the URL doesn't use RTSP, but still try to capture a frame if a camera address is present.
                address = urlsplit(url)
                if address.scheme.lower() != "rtsp":
                    protocol_note = "Warning: supplied link uses " + (address.scheme or "no protocol") + ", not RTSP.\n"

                if not address.hostname:
                    message = "Invalid URL: missing camera address."
                else:
                    #Run FFmpeg to capture a single frame from the camera URL with  a 15 second timeout.
                    command = [ffmpeg, "-i", url, "-frames:v", "1", str(screenshot)]
                    result = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

                    if (
                        result.returncode == 0
                        and screenshot.exists()
                        and screenshot.stat().st_size > 0
                    ):
                        message = "Frame captured. Picture saved: " + screenshot.name
                    else:
                        screenshot.unlink(missing_ok=True)
                        message = "Video check failed. No picture saved."
                        details = "FFmpeg exit code: " + str(result.returncode)
                        details += "\n" + (result.stderr.strip() or "No frame received.")

            except subprocess.TimeoutExpired as error:
                screenshot.unlink(missing_ok=True)
                message = "Timed out after 15 seconds. No frame captured."
                #Convert any FFmpeg messages from bytes to text so they can be saved in the error log.
                details = error.stderr or b""
                if isinstance(details, bytes):
                    details = details.decode(errors="replace")
                details = message + "\n" + details

            except FileNotFoundError:
                message = "FFmpeg not found. Check the installation and PATH."
                details = message

            except ValueError as error:
                message = "Invalid URL: " + str(error)

            #Save error details separately and write a short result for each camera. 
            if details:
                error_file.write_text(name + "\n" + details + "\n", encoding="utf-8")
                message += " Error details: " + error_file.name

            message = protocol_note + message
            report.write_text(name + "\n" + message + "\n", encoding="utf-8")
            print(message)

#Choose the camera list, check it, then open the results.
def run_checks():
    csv_file = filedialog.askopenfilename(filetypes=[("Camera CSV", "*.csv")])
    if csv_file:
        try:
            check_cameras(csv_file, folder / "Results", ffmpeg)
            os.startfile(folder / "Results")
        except Exception as error:
            messagebox.showerror("Checks stopped", str(error))

if __name__ == "__main__":
    #Use the files beside this script when running Python.
    folder = Path(__file__).parent
    app_files = folder
    ffmpeg = "ffmpeg"
    #PyInstaller provides _MEIPASS when running the packaged application.
    if hasattr(sys, "_MEIPASS"):
        folder = Path(sys.executable).parent
        app_files = Path(sys._MEIPASS)
        ffmpeg = str(app_files / "ffmpeg.exe")

    #Create the themed window with one button.
    window = ui.Window(title="Camera Stream Diagnostic Tool", themename="cosmo", size=(480, 240))
    logo = PhotoImage(file=str(app_files / "protex_logo.png"))
    ui.Label(window, image=logo).pack(pady=(25, 12))
    ui.Label(window, text="Camera Stream Diagnostic Tool", font=("Segoe UI", 14)).pack(pady=(0, 20))
    ui.Button(window, text="Choose CSV and run checks", command=run_checks, bootstyle="primary", padding=(24, 12)).pack()
    window.mainloop()
