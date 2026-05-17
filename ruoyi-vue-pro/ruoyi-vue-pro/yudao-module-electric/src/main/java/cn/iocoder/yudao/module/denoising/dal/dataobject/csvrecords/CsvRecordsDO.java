package cn.iocoder.yudao.module.denoising.dal.dataobject.csvrecords;

import lombok.*;
import java.util.*;
import java.time.LocalDateTime;
import com.baomidou.mybatisplus.annotation.*;
import cn.iocoder.yudao.framework.mybatis.core.dataobject.BaseDO;

/**
 * 包含带噪和纯净信号的CSV文件记录 DO
 *
 * @author 芋道源码
 */
@TableName("denoising_csv_records")
@KeySequence("denoising_csv_records_seq") // 用于 Oracle、PostgreSQL、Kingbase、DB2、H2 数据库的主键自增。如果是 MySQL 等数据库，可不写。
@Data
@EqualsAndHashCode(callSuper = true)
@ToString(callSuper = true)
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class CsvRecordsDO extends BaseDO {

    /**
     * 主键ID
     */
    @TableId
    private Integer id;
    /**
     * 原始CSV文件名
     */
    @TableField("file_name")
    private String fileName;
    /**
     * CSV文件的完整存储路径
     */
    @TableField("csv_file_path")
    private String csvFilePath;
    /**
     * 信号类型 (例如：数据报文信号)
     */
    @TableField("signal_type")
    private String signalType;
    /**
     * 传输介质 (例如：被复线)
     */
    @TableField("medium")
    private String medium;
    /**
     * 采样率 (Hz)
     */
    @TableField("sample_rate")
    private Double sampleRate;
    /**
     * 样本长度 (点数)
     */
    @TableField("sample_length")
    private Integer sampleLength;
    /**
     * 信号特定参数值
     */
    @TableField("signal_param_value")
    private String signalParamValue;
    /**
     * 记录处理时间
     */
    @TableField("processed_at")
    private LocalDateTime processedAt;

}