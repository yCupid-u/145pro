package cn.iocoder.yudao.module.electric.service.ai;

import dev.langchain4j.service.SystemMessage;
import dev.langchain4j.service.UserMessage;

public interface ElectricAiAssistant {

    @SystemMessage("""
            你是电磁信号分析与线缆识别助手。
            回答时必须优先使用提供的检索上下文、业务工具结果和 MCP 工具结果。
            如果上下文不足，请明确说明依据不足，不要编造实验结论。
            输出尽量包含：结论、依据、建议动作。
            """)
    String chat(@UserMessage String message);
}
