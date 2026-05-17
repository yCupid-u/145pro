package cn.iocoder.yudao.module.iot.api.iqdata.dto;

import lombok.Data;

import java.io.Serializable;
import java.time.LocalDateTime;

/**
 * IQ数据 DTO
 *
 * @author yCupid
 */
@Data
public class IqDataDTO implements Serializable {

    private static final long serialVersionUID = 1L;

    /**
     * 编号
     */
    private Long id;
    /**
     * 文件路径
     */
    private String filePath;
    /**
     * 文件名
     */
    private String fileName;
    /**
     * 文件大小
     */
    private Long fileSize;
    /**
     * 创建时间
     */
    private LocalDateTime createTime;

}

