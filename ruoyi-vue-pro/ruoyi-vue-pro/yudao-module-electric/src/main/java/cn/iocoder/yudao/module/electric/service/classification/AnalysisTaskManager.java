package cn.iocoder.yudao.module.electric.service.classification;

import cn.iocoder.yudao.module.electric.controller.admin.classification.vo.TwoLayerClassificationResultVO;
import lombok.Data;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.time.LocalDateTime;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

/**
 * 分析任务管理器
 * 用于管理异步分析任务的状态和进度
 */
@Component
public class AnalysisTaskManager {
    
    private final Map<String, TaskStatus> taskStatusMap = new ConcurrentHashMap<>();
    
    @Data
    public static class TaskStatus {
        private String taskId;
        private String status; // "processing", "completed", "error"
        private String message;
        private int percentage;
        private int currentFile;
        private int totalFiles;
        private int currentSlice;
        private int totalSlices;
        private long elapsedTime;
        private LocalDateTime startTime;
        private TwoLayerClassificationResultVO results;
    }
    
    /**
     * 创建新任务
     */
    public String createTask(int totalFiles) {
        String taskId = UUID.randomUUID().toString();
        TaskStatus status = new TaskStatus();
        status.setTaskId(taskId);
        status.setStatus("processing");
        status.setMessage("任务已启动");
        status.setPercentage(0);
        status.setTotalFiles(totalFiles);
        status.setStartTime(LocalDateTime.now());
        taskStatusMap.put(taskId, status);
        return taskId;
    }
    
    /**
     * 更新任务状态
     */
    public void updateTask(String taskId, String status, String message, int percentage) {
        TaskStatus task = taskStatusMap.get(taskId);
        if (task != null) {
            task.setStatus(status);
            task.setMessage(message);
            task.setPercentage(percentage);
            task.setElapsedTime(Duration.between(task.getStartTime(), LocalDateTime.now()).getSeconds());
        }
    }
    
    /**
     * 更新文件处理进度
     */
    public void updateFileProgress(String taskId, int currentFile, String message) {
        TaskStatus task = taskStatusMap.get(taskId);
        if (task != null) {
            task.setCurrentFile(currentFile);
            task.setMessage(message);
            task.setPercentage(Math.min(95, (currentFile * 100) / task.getTotalFiles()));
            task.setElapsedTime(Duration.between(task.getStartTime(), LocalDateTime.now()).getSeconds());
        }
    }
    
    /**
     * 完成任务
     */
    public void completeTask(String taskId, TwoLayerClassificationResultVO results) {
        TaskStatus task = taskStatusMap.get(taskId);
        if (task != null) {
            task.setStatus("completed");
            task.setMessage("分析完成");
            task.setPercentage(100);
            task.setResults(results);
            task.setElapsedTime(Duration.between(task.getStartTime(), LocalDateTime.now()).getSeconds());
        }
    }
    
    /**
     * 标记任务失败
     */
    public void errorTask(String taskId, String errorMessage) {
        TaskStatus task = taskStatusMap.get(taskId);
        if (task != null) {
            task.setStatus("error");
            task.setMessage(errorMessage);
            task.setElapsedTime(Duration.between(task.getStartTime(), LocalDateTime.now()).getSeconds());
        }
    }
    
    /**
     * 获取任务状态
     */
    public TaskStatus getTask(String taskId) {
        return taskStatusMap.get(taskId);
    }
    
    /**
     * 清理过期任务（超过1小时）
     */
    public void cleanupExpiredTasks() {
        LocalDateTime now = LocalDateTime.now();
        taskStatusMap.entrySet().removeIf(entry -> {
            LocalDateTime startTime = entry.getValue().getStartTime();
            return Duration.between(startTime, now).toHours() > 1;
        });
    }
}
