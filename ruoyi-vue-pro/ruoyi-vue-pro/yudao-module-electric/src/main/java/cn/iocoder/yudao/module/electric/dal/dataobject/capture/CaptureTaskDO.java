package cn.iocoder.yudao.module.electric.dal.dataobject.capture;

import cn.iocoder.yudao.framework.mybatis.core.dataobject.BaseDO;
import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.EqualsAndHashCode;
import lombok.NoArgsConstructor;
import lombok.ToString;

import java.time.LocalDateTime;

@TableName("electric_capture_task")
@Data
@EqualsAndHashCode(callSuper = true)
@ToString(callSuper = true)
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class CaptureTaskDO extends BaseDO {

    @TableId(value = "task_id", type = IdType.INPUT)
    private String taskId;

    private String status;

    private Integer progress;

    private String message;

    private String filename;

    private String medium;

    private String signalType;

    private String signalSpecialType;

    private String requestJson;

    private Integer fileCount;

    private Double sampleRate;

    private Double scaleFactor;

    private LocalDateTime completedTime;

    private String errorMessage;
}
