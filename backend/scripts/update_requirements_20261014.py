"""Append teacher-review requirements to the canonical course requirements DOCX.

Uses python-docx from the Codex bundled document runtime. Run once; the row
guard makes a repeated run safe.
"""

from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / 'docs' / 'AI照相馆系统需求分析文档.docx'

FEATURES = [
    ('F37', '千问图像模型接入', '通过统一接口调用百炼图像模型；记录任务、失败原因与用户原图上云授权。'),
    ('F38', '本地扩散模型接入', '在本地引擎可用时生成照片；模型或权重未就绪时明确标注模拟或不可用状态。'),
    ('F39', '双引擎任务编排', '根据创作类型和用户选择分配本地或云端路线，统一展示任务进度与错误。'),
    ('F40', '独立证件照制作', '从主导航进入证件照专页，上传单人正面照，选择一寸、二寸或小二寸及白、蓝、红底，完成质检、真实抠图、裁剪、合成与作品保存。'),
    ('F41', '分组人像精修', '提供自然原生、清透日常、影棚质感预设；可分别调节磨皮、肤色提亮、亮度、对比度、高光、阴影、冷暖、饱和度及锐度，并与原图对比。'),
    ('F42', '证件照交付指导', '展示规格毫米与像素、拍摄建议；保存后下载300 DPI电子照和六寸排版图，并提示以具体机构的正式要求为准。'),
    ('F43', '用途规则校验', '后续按考试或机构的现行规则校验尺寸、背景、头部占比和文件大小，保留规则来源、日期与版本。'),
    ('F44', '局部修瑕与五官微调', '后续支持局部祛痘/瑕疵与可撤销微调，避免改变人物身份特征；当前未提供局部编辑接口。'),
    ('F45', '批量排版与多规格导出', '后续从同一张通过检测的原图生成多个规格，并按纸张、边距及张数配置排版。'),
]


def insert_before(document, anchor, text, style='Normal'):
    paragraph = document.add_paragraph(text, style=style)
    anchor._p.addprevious(paragraph._p)
    return paragraph


def main():
    document = Document(PATH)
    table = document.tables[1]
    existing = {row.cells[0].text for row in table.rows}
    for code, title, description in FEATURES:
        if code in existing:
            continue
        row = deepcopy(table.rows[-1]._tr)
        table._tbl.append(row)
        cells = table.rows[-1].cells
        for cell, value in zip(cells, (code, title, description)):
            cell.text = value

    for current_table in document.tables:
        for row in current_table.rows:
            properties = row._tr.get_or_add_trPr()
            if properties.find(qn('w:cantSplit')) is None:
                properties.append(OxmlElement('w:cantSplit'))

    header = table.rows[0]._tr.get_or_add_trPr()
    if header.find(qn('w:tblHeader')) is None:
        header.append(OxmlElement('w:tblHeader'))

    for paragraph in document.paragraphs:
        if paragraph.text.startswith('系统功能需求至少包含以下32项功能'):
            paragraph.text = '系统功能需求共45项，覆盖用户端、AI影像处理端、订单服务端和后台管理端。其中F40–F42为教师验收后已实现的功能扩展，F43–F45为下一阶段需求。'
        elif paragraph.text.startswith('从需求规模来看，本方案共设计36项功能'):
            paragraph.text = '从需求规模来看，本方案共设计45项功能。F37–F39对应云端模型、本地模型与任务编排；F40–F42是本轮可演示扩展；F43–F45列入后续迭代。需求实现状态和接口边界见《AI照相馆-验收优化需求与系统设计》。'
        elif paragraph.text == '13. 需求分析总结':
            paragraph.text = '14. 需求分析总结'

    anchor = next(p for p in document.paragraphs if p.text == '14. 需求分析总结')
    if not any(p.text == '13. 教师验收反馈与需求增补' for p in document.paragraphs):
        insert_before(document, anchor, '13. 教师验收反馈与需求增补', 'Heading 1')
        insert_before(document, anchor, '证件照从通用创作页独立出来，形成“上传与质检—选规格/底色—本地抠图合成—保存与下载”的明确流程。当前支持一寸、二寸、小二寸和白、蓝、红三种底色，提供高清电子照及六寸排版；具体考试或机构要求仍需用户核对。')
        insert_before(document, anchor, '人像精修从四项基础调节扩展为肌肤、光影、色彩与细节三组九项参数，并提供三种可编辑预设。处理采用本地OpenCV/NumPy算法；滑杆调整后需点击处理更新预览，可通过分割线与原图对比并保存作品。当前未实现智能祛痘、瘦脸或眼睛放大等局部微调。')
        insert_before(document, anchor, '下一阶段优先增加特定用途的规则校验与局部修瑕，其后再做多规格批量导出。上述功能在通过实现与验收前均应明确标注为规划中，不作为现阶段已交付能力。')

    document.save(PATH)
    print(PATH)


if __name__ == '__main__':
    main()
