import sys
import threading
import queue
from sm_api import *
from ctypes import *
import time
import datetime
import os

# Settings
CENTER_FREQ = 2.6e9
SAMPLE_RATE = 160e6
BANDWIDTH = 160e6
SAMPLES_PER_CAPTURE = 1024 * 1024
CAPTURE_SECONDS = 2  # 采集2秒作为演示

# Calculated variables
SAMPLES_TOTAL = int(CAPTURE_SECONDS * SAMPLE_RATE)
NUM_CAPTURES = int(SAMPLES_TOTAL / SAMPLES_PER_CAPTURE)

# Generate a unique filename
timestamp = datetime.datetime.now().strftime("%m-%d-%Hh%Mm%Ss")
filename = f"IQ_{timestamp}_{int(CENTER_FREQ / 1e6)}MHz.iq"

# A thread-safe queue to hold data between threads
data_queue = queue.Queue(maxsize=100)  # 队列最大可以缓存100个数据块
stop_event = threading.Event()
total_lost_samples = 0


# --- 线程1: 采集者 (从设备获取数据) ---
def acquisition_thread(handle):
    global total_lost_samples
    for i in range(NUM_CAPTURES):
        if stop_event.is_set():
            break
        result = sm_get_IQ(handle, SAMPLES_PER_CAPTURE, 0, SM_FALSE)
        sample_loss = result["sample_loss"]
        if sample_loss > 0:
            print(f"\n--- WARNING: {sample_loss} samples lost! ---")
            total_lost_samples += sample_loss

        # 将获取的数据放入队列
        data_queue.put(result["iq_buf"])

    # 发送一个信号告诉写入线程可以结束了
    data_queue.put(None)
    print("\nAcquisition thread finished.")


# --- 线程2: 写入者 (将数据写入文件) ---
def writer_thread(filepath, total_captures):
    bytes_written = 0
    captures_written = 0
    print(f"Writer thread started. Writing to {filepath}...")
    with open(filepath, "wb") as fp:
        while not stop_event.is_set():
            try:
                # 从队列中获取数据，如果1秒内没有数据则超时
                iq_buf = data_queue.get(timeout=1)

                # 如果获取到None，说明采集结束
                if iq_buf is None:
                    break

                fp.write(iq_buf)
                captures_written += 1
                bytes_written += iq_buf.nbytes

                # 更新进度条
                progress = captures_written / total_captures
                bar_len = 40
                filled_len = int(round(bar_len * progress))
                percents = round(100.0 * progress, 1)
                bar = '=' * filled_len + '-' * (bar_len - filled_len)
                sys.stdout.write(f'[{bar}] {percents}% ({bytes_written / 1024 / 1024:.1f} MB)\r')
                sys.stdout.flush()

            except queue.Empty:
                print("Writer queue is empty, waiting for data...")
                continue
    print("\nWriter thread finished.")


# --- Main ---
def main():
    handle = c_int(0)
    # Open device
    if sm_open_device(byref(handle)) != SM_OK:
        print("Error: Unable to open device")
        exit()

    # Set settings
    sm_set_center_freq(handle, CENTER_FREQ)
    sm_set_sample_rate(handle, SAMPLE_RATE)
    sm_set_bandwidth(handle, BANDWIDTH)

    # Start acquisition
    if sm_start_acquisition(handle) != SM_OK:
        print("Error: Unable to start acquisition")
        exit()

    # 创建并启动线程
    acq_thread = threading.Thread(target=acquisition_thread, args=(handle,))
    wrt_thread = threading.Thread(target=writer_thread, args=(filename, NUM_CAPTURES))

    acq_thread.start()
    wrt_thread.start()

    # 等待两个线程都结束
    acq_thread.join()
    wrt_thread.join()

    # 停止并关闭设备
    sm_stop_acquisition(handle)
    sm_close_device(handle)

    print("\n--- ACQUISITION SUMMARY ---")
    if total_lost_samples > 0:
        print(f"CRITICAL: Total samples lost during acquisition: {total_lost_samples}")
    else:
        print("Acquisition complete. No sample loss detected.")


if __name__ == "__main__":
    main()