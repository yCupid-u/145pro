package cn.iocoder.yudao.module.electric.service.ai;

import cn.iocoder.yudao.module.electric.controller.admin.ai.vo.ElectricAiChatReqVO;
import cn.iocoder.yudao.module.electric.controller.admin.ai.vo.ElectricAiChatRespVO;
import cn.iocoder.yudao.module.electric.controller.admin.ai.vo.ElectricAiIndexSamplesReqVO;
import cn.iocoder.yudao.module.electric.controller.admin.ai.vo.ElectricAiIndexTextReqVO;

public interface ElectricAiService {

    ElectricAiChatRespVO chat(ElectricAiChatReqVO reqVO);

    Integer indexSamples(ElectricAiIndexSamplesReqVO reqVO);

    Integer indexText(ElectricAiIndexTextReqVO reqVO);
}
