# main.py
import os
import tempfile
from pathlib import Path
import numpy as np
from numpy import log
from scipy.fftpack import fft, fftshift
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import uvicorn
from typing import List, Optional

# --- Configuration & Constants ---
# REMOVED: The BASELINE_CABLE_FOLDERS list is no longer needed.

# This map will now be used to rank the files passed in a single request against each other.
PERCENTAGE_MAP = {
    0: '0% (Rank 1)',
    1: '20% (Rank 2)',
    2: '40% (Rank 3)',
    3: '60% (Rank 4)',
    4: '80% (Rank 5)',
    5: '100% (Rank 6)'
}


# --- Helper Functions (No changes needed here) ---
def cut_iq_file(source_file_path: str, output_dir: str, num_cuts: int = 5):
    source_path = Path(source_file_path)
    if not source_path.is_file():
        raise FileNotFoundError(f"Source file not found: {source_file_path}")
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    data = np.fromfile(source_path, dtype='float32')
    total_samples = len(data) // 2
    if total_samples == 0:
        raise ValueError("The IQ file is empty or has an invalid format.")
    cut_len_samples = total_samples // num_cuts
    if cut_len_samples == 0:
        raise ValueError(f"File is too small to be split into {num_cuts} parts.")
    file_name = source_path.stem
    for i in range(num_cuts):
        start_index = i * cut_len_samples * 2
        end_index = (i + 1) * cut_len_samples * 2
        part_data = data[start_index:end_index] if i < num_cuts - 1 else data[start_index:]
        output_filename = Path(output_dir) / f"{file_name}_part_{i}.iq"
        part_data.tofile(output_filename)
    print(f"Successfully cut '{source_file_path}' into {num_cuts} parts in '{output_dir}'")


def time2fft(data_I, data_Q):
    data_complex = data_I + 1j * data_Q
    data_fft = fftshift(fft(data_complex))
    return 20 * log(abs(data_fft) + 1e-5) - 60


def process_single_iq_file(file_path: Path, dtype=np.float32):
    if not file_path.exists():
        raise FileNotFoundError(f"File does not exist: {file_path}")
    data = np.fromfile(file_path, dtype=dtype)
    data_I = data[::2]
    data_Q = data[1::2]
    fft_result = time2fft(data_I, data_Q)
    center_index = len(fft_result) // 2
    start_idx = max(0, center_index - 10000)
    end_idx = min(len(fft_result), center_index + 10001)
    return np.max(fft_result[start_idx:end_idx])


def process_iq_folder(folder_path: str):
    folder = Path(folder_path)
    if not folder.is_dir():
        raise NotADirectoryError(f"Not a valid folder: {folder_path}")
    iq_files = list(folder.glob("*.iq"))
    if not iq_files:
        return None
    magnitudes = [process_single_iq_file(file) for file in iq_files]
    if not magnitudes:
        return None
    avg_mag = np.mean(magnitudes)
    print(f"Folder '{folder.name}' - Average Max Magnitude: {avg_mag:.2f} (from {len(magnitudes)} files)")
    return avg_mag


# --- FastAPI Application ---
app = FastAPI(
    title="IQ File Ranker API",
    description="This API receives a list of IQ files, ranks them by signal magnitude, and returns the sorted list.",
    version="3.0.0"
)


# --- API Models (MODIFIED) ---
class IQBatchRequest(BaseModel):
    iq_file_paths: List[str] = Field(..., example=[
        r"C:\files\signal_strong.iq",
        r"C:\files\signal_weak.iq",
        r"C:\files\signal_medium.iq"
    ])


# The response model is simplified as it no longer contains baseline details.
class IQRankResponse(BaseModel):
    processed_file: str
    classification: str
    average_magnitude: float
    error: Optional[str] = None


# --- API Endpoint (REWRITTEN) ---
@app.post("/rank_iq_files/", response_model=List[IQRankResponse])
async def rank_iq_files_endpoint(request: IQBatchRequest):
    """
    Receives a list of IQ file paths, processes each, sorts them by signal magnitude,
    and returns a ranked list.
    """
    # 1. Process all input files and calculate their individual magnitudes.
    processing_results = []
    for input_path in request.iq_file_paths:
        try:
            if not os.path.exists(input_path):
                raise FileNotFoundError(f"Input file not found: {input_path}")

            with tempfile.TemporaryDirectory() as temp_dir:
                cut_iq_file(source_file_path=input_path, output_dir=temp_dir, num_cuts=5)
                avg_mag = process_iq_folder(temp_dir)
                if avg_mag is None:
                    raise ValueError("Could not process the provided IQ file after cutting.")

                processing_results.append({
                    "processed_file": input_path,
                    "average_magnitude": avg_mag
                })

        except Exception as e:
            # If a file fails, record it with an error and a very low magnitude
            # so it sorts to the bottom.
            processing_results.append({
                "processed_file": input_path,
                "average_magnitude": -float('inf'),  # Ensures errors are always last
                "error": str(e)
            })

    # 2. Sort the collected results based on magnitude, from highest to lowest.
    sorted_results = sorted(processing_results, key=lambda x: x['average_magnitude'], reverse=True)

    # 3. Build the final response list, assigning ranks based on the sorted order.
    final_response = []
    for i, result in enumerate(sorted_results):
        # Determine the classification based on its rank (position in the sorted list)
        if "error" in result:
            classification = "Error"
            avg_mag_val = 0.0
        else:
            # Use the PERCENTAGE_MAP or a fallback "Rank X" for classification
            classification = PERCENTAGE_MAP.get(i, f"Rank {i + 1}")
            avg_mag_val = round(result["average_magnitude"], 2)

        final_response.append(IQRankResponse(
            processed_file=result["processed_file"],
            classification=classification,
            average_magnitude=avg_mag_val,
            error=result.get("error")
        ))

    return final_response


# --- Main Execution Block ---
if __name__ == "__main__":
    uvicorn.run(app, host="localhost", port=8001)