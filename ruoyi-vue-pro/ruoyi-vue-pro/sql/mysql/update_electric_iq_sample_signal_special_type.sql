-- 为electric_iq_sample表添加signal_special_type字段
-- 执行时间：2025-08-02

ALTER TABLE electric_iq_sample 
ADD COLUMN signal_special_type VARCHAR(100) COMMENT '信号特殊类型' AFTER signal_type;

-- 可选：为已存在的记录设置默认值
-- UPDATE electric_iq_sample SET signal_special_type = '普通信号' WHERE signal_special_type IS NULL;
