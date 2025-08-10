import os
import time
import threading
import psutil
import shutil
import pandas as pd
import mimetypes
from datetime import datetime
from PyQt5 import QtCore, QtGui, QtWidgets
from fpdf import FPDF
import matplotlib.pyplot as plt


# Functions for drive detection, data acquisition, metadata extraction, and analysis
def get_removable_drives():
    removable_drives = []
    partitions = psutil.disk_partitions(all=False)
    for partition in partitions:
        if 'removable' in partition.opts or partition.fstype == 'vfat':
            removable_drives.append(partition.device)
    return removable_drives


def start_data_acquisition(drive, progress_bar, log_text):
    destination_dir = os.path.join("acquired_data", os.path.basename(drive))
    os.makedirs(destination_dir, exist_ok=True)
    total_files = sum(len(files) for _, _, files in os.walk(drive))
    copied_files = 0
    start_time = time.time()
    for root, dirs, files in os.walk(drive):
        for file in files:
            file_path = os.path.join(root, file)
            try:
                shutil.copy(file_path, destination_dir)
                copied_files += 1
                progress_percentage = (copied_files / total_files) * 100
                progress_bar.setValue(int(progress_percentage))
                elapsed_time = time.time() - start_time
                remaining_time = (elapsed_time / copied_files) * (total_files - copied_files)
                log_text.append(f"Copied: {file_path} ({progress_percentage:.2f}%)")
            except Exception as e:
                log_text.append(f'Failed to copy {file_path}: {e}')
    return destination_dir


def get_file_metadata(file_path):
    try:
        metadata = {
            "File Name": os.path.basename(file_path),
            "File Path": file_path,
            "Size (Bytes)": os.path.getsize(file_path),
            "Creation Time": datetime.fromtimestamp(os.path.getctime(file_path)).strftime('%Y-%m-%d %H:%M:%S'),
            "Modification Time": datetime.fromtimestamp(os.path.getmtime(file_path)).strftime('%Y-%m-%d %H:%M:%S'),
            "File Type": mimetypes.guess_type(file_path)[0] or "Unknown"
        }
        return metadata
    except Exception as e:
        print(f"Error extracting metadata for {file_path}: {e}")
        return None


def scan_directory(directory_path, log_text):
    metadata_list = []
    for root, dirs, files in os.walk(directory_path):
        for file in files:
            file_path = os.path.join(root, file)
            metadata = get_file_metadata(file_path)
            if metadata:
                metadata_list.append(metadata)
                log_text.append(f"Metadata extracted: {metadata['File Name']}")
    return metadata_list


def save_metadata_to_csv(metadata_list, output_file):
    if metadata_list:
        df = pd.DataFrame(metadata_list)
        df.to_csv(output_file, index=False)
        print(f"Metadata saved to {output_file}")
    else:
        print("No metadata to save.")


def save_metadata_to_pdf(metadata_list, output_file):
    if metadata_list:
        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()
        pdf.set_font("Arial", size=12)
        pdf.cell(200, 10, txt="File Metadata", ln=True, align='C')
        pdf.ln(10)  # Line break
        for metadata in metadata_list:
            for key, value in metadata.items():
                pdf.cell(200, 10, txt=f"{key}: {value}", ln=True)
            pdf.ln(5)  # Line break between entries
        pdf.output(output_file)
        print(f"Metadata saved to {output_file}")
    else:
        print("No metadata to save.")


def analyze_file_metadata(metadata_list):
    df = pd.DataFrame(metadata_list)
    total_files = len(df)
    total_size = df["Size (Bytes)"].sum()
    avg_size = df["Size (Bytes)"].mean()
    file_type_counts = df["File Type"].value_counts()
    analysis_result = {
        "Total Files": total_files,
        "Total Size (Bytes)": total_size,
        "Average File Size (Bytes)": avg_size,
        "File Type Distribution": file_type_counts.to_string()
    }
    return analysis_result


def plot_file_type_distribution(metadata_list):
    df = pd.DataFrame(metadata_list)
    file_type_counts = df["File Type"].value_counts()
    plt.figure(figsize=(10, 6))
    file_type_counts.plot(kind='bar', color='skyblue')
    plt.title("File Type Distribution")
    plt.xlabel("File Type")
    plt.ylabel("Count")
    plt.tight_layout()
    plt.show(block=False)







# Add this function to handle previewing metadata
def preview_metadata(metadata_list, parent):
    if not metadata_list:
        QtWidgets.QMessageBox.warning(parent, "No Data", "No metadata available to preview. Please extract data first.")
        return
    
    preview_dialog = QtWidgets.QDialog(parent)
    preview_dialog.setWindowTitle("Preview Metadata")
    preview_dialog.resize(800, 600)
    
    layout = QtWidgets.QVBoxLayout(preview_dialog)
    
    table = QtWidgets.QTableWidget(preview_dialog)
    table.setRowCount(len(metadata_list))
    table.setColumnCount(len(metadata_list[0]))
    table.setHorizontalHeaderLabels(metadata_list[0].keys())
    table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
    
    for row_idx, metadata in enumerate(metadata_list):
        for col_idx, (key, value) in enumerate(metadata.items()):
            table.setItem(row_idx, col_idx, QtWidgets.QTableWidgetItem(str(value)))
    
    layout.addWidget(table)
    close_button = QtWidgets.QPushButton("Close", preview_dialog)
    close_button.clicked.connect(preview_dialog.close)
    layout.addWidget(close_button)
    
    preview_dialog.exec_()

# Update the create_extraction_tab function to add the preview button
def create_extraction_tab(self):
    extraction_tab = QtWidgets.QWidget()
    extraction_layout = QtWidgets.QVBoxLayout(extraction_tab)
    
    self.extract_button = QtWidgets.QPushButton("Extract Data and Save Metadata", extraction_tab)
    self.extract_button.clicked.connect(self.extract_and_save)
    extraction_layout.addWidget(self.extract_button)
    
    self.preview_button = QtWidgets.QPushButton("Preview Data and Metadata", extraction_tab)
    self.preview_button.clicked.connect(lambda: preview_metadata(self.metadata_list, self))
    extraction_layout.addWidget(self.preview_button)
    
    self.pdf_report_button = QtWidgets.QPushButton("Generate PDF Report", extraction_tab)
    self.pdf_report_button.clicked.connect(self.generate_pdf_report)
    extraction_layout.addWidget(self.pdf_report_button)
    
    return extraction_tab



class DataExtractionTool(QtWidgets.QWidget):
    new_drive_detected = QtCore.pyqtSignal(str)  # Signal for new drive detection

    def __init__(self):
        super().__init__()
        self.initUI()
        self.previous_drives = set(get_removable_drives())

    def initUI(self):
        self.setWindowTitle("Data Extraction and Analysis Tool By SKD")
        self.setGeometry(200, 200, 600, 600)

        # Set style for the window
        self.setStyleSheet("""
            QWidget {
                background-color: #F7F7F7; 
                font-family: Arial, sans-serif;
                font-size: 12pt;
            }
            QPushButton {
                background-color: #007BFF;
                color: white;
                border-radius: 5px;
                padding: 10px;
                font-size: 14px;
                min-width: 150px;
            }
            QPushButton:hover {
                background-color: #0056b3;
            }
            QTextEdit {
                background-color: #FFFFFF;
                color: #333333;
                border-radius: 5px;
                padding: 10px;
            }
            QProgressBar {
                background-color: #E0E0E0;
                border-radius: 5px;
                height: 20px;
            }
            QProgressBar::chunk {
                background-color: #28a745;
                border-radius: 5px;
            }
        """)

        main_layout = QtWidgets.QVBoxLayout(self)

        # Create tabs for monitoring, extraction, and analysis
        monitor_tab = self.create_monitor_tab()
        extraction_tab = self.create_extraction_tab()
        analysis_tab = self.create_analysis_tab()

        # Add tabs to the main layout
        tab_widget = QtWidgets.QTabWidget(self)
        tab_widget.addTab(monitor_tab, "Drive Monitoring")
        tab_widget.addTab(extraction_tab, "Data Extraction")
        tab_widget.addTab(analysis_tab, "Analysis")

        main_layout.addWidget(tab_widget)

        # Progress Bar
        self.progress_bar = QtWidgets.QProgressBar(self)
        self.progress_bar.setRange(0, 100)
        main_layout.addWidget(self.progress_bar)

        # Output Area with Scrollable Text
        self.output_text = QtWidgets.QTextEdit(self)
        self.output_text.setReadOnly(True)
        main_layout.addWidget(self.output_text)

        self.metadata_list = []

        # Connect the signal for new drive detection
        self.new_drive_detected.connect(self.handle_new_drive)

    def create_monitor_tab(self):
        monitor_tab = QtWidgets.QWidget()
        monitor_layout = QtWidgets.QVBoxLayout(monitor_tab)

        self.monitor_button = QtWidgets.QPushButton("Start Monitoring", monitor_tab)
        self.monitor_button.setToolTip("Monitor for new removable drives")
        self.monitor_button.clicked.connect(self.monitor_drives)
        monitor_layout.addWidget(self.monitor_button)

        return monitor_tab

    def create_extraction_tab(self):
        extraction_tab = QtWidgets.QWidget()
        extraction_layout = QtWidgets.QVBoxLayout(extraction_tab)

        self.extract_button = QtWidgets.QPushButton("Extract Data and Save Metadata", extraction_tab)
        self.extract_button.setToolTip("Extract data from the selected drive and save metadata")
        self.extract_button.clicked.connect(self.extract_and_save)
        extraction_layout.addWidget(self.extract_button)

        self.pdf_report_button = QtWidgets.QPushButton("Generate PDF Report", extraction_tab)
        self.pdf_report_button.setToolTip("Generate a PDF report of extracted metadata")
        self.pdf_report_button.clicked.connect(self.generate_pdf_report)
        extraction_layout.addWidget(self.pdf_report_button)

        return extraction_tab

    def create_analysis_tab(self):
        analysis_tab = QtWidgets.QWidget()
        analysis_layout = QtWidgets.QVBoxLayout(analysis_tab)

        self.analyze_button = QtWidgets.QPushButton("Analyze Data", analysis_tab)
        self.analyze_button.setToolTip("Analyze extracted metadata")
        self.analyze_button.clicked.connect(self.perform_analysis)
        analysis_layout.addWidget(self.analyze_button)

        self.plot_button = QtWidgets.QPushButton("Plot File Type Distribution", analysis_tab)
        self.plot_button.setToolTip("Plot distribution of file types in the data")
        self.plot_button.clicked.connect(self.plot_distribution)
        analysis_layout.addWidget(self.plot_button)

        return analysis_tab

    def monitor_drives(self):
        def background_monitor():
            while True:
                new_drives = set(get_removable_drives()) - self.previous_drives
                if new_drives:
                    for drive in new_drives:
                        self.new_drive_detected.emit(drive)  # Emit signal when new drive is detected
                self.previous_drives = set(get_removable_drives())
                time.sleep(5)

        threading.Thread(target=background_monitor, daemon=True).start()

    def handle_new_drive(self, drive):
        QtWidgets.QMessageBox.information(self, "New Drive Detected", f"New removable drive detected: {drive}")

    def extract_and_save(self):
        folder_dialog = QtWidgets.QFileDialog(self)
        selected_drive = folder_dialog.getExistingDirectory(self, "Select Drive to Scan")
        if selected_drive:
            self.progress_bar.setValue(0)
            self.output_text.append(f"Starting extraction from {selected_drive}")
            destination_dir = start_data_acquisition(selected_drive, self.progress_bar, self.output_text)
            self.metadata_list = scan_directory(destination_dir, self.output_text)

            format_choice, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Save Metadata", "",
                                                                     "CSV Files (*.csv);;PDF Files (*.pdf)")
            if format_choice:
                if format_choice.endswith(".csv"):
                    save_metadata_to_csv(self.metadata_list, format_choice)
                elif format_choice.endswith(".pdf"):
                    save_metadata_to_pdf(self.metadata_list, format_choice)
                self.output_text.append(f"Metadata saved to {format_choice}")
        else:
            QtWidgets.QMessageBox.warning(self, "No Drive Selected", "Please select a drive to scan.")

    def generate_pdf_report(self):
        # Generates a PDF report
        if self.metadata_list:
            folder_dialog = QtWidgets.QFileDialog(self)
            output_file, _ = folder_dialog.getSaveFileName(self, "Save Report", "", "PDF Files (*.pdf)")
            if output_file:
                save_metadata_to_pdf(self.metadata_list, output_file)
                self.output_text.append(f"Report saved to {output_file}")
        else:
            QtWidgets.QMessageBox.warning(self, "No Metadata", "No metadata available to generate report.")

    def perform_analysis(self):
        if self.metadata_list:
            analysis_result = analyze_file_metadata(self.metadata_list)
            self.output_text.append("Data Analysis Results:")
            for key, value in analysis_result.items():
                self.output_text.append(f"{key}: {value}")
        else:
            QtWidgets.QMessageBox.warning(self, "No Metadata",
                                          "No metadata available for analysis. Please extract data first.")

    def plot_distribution(self):
        if self.metadata_list:
            plot_file_type_distribution(self.metadata_list)
        else:
            QtWidgets.QMessageBox.warning(self, "No Metadata",
                                          "No metadata available for plotting. Please extract data first.")
            
    def create_extraction_tab(self):
        return create_extraction_tab(self)


if __name__ == "__main__":
    app = QtWidgets.QApplication([])
    window = DataExtractionTool()
    window.show()
    app.exec_()
