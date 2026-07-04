# -*- coding: utf-8 -*-
"""公开标准数据源：GB/T、HG/T、ISO 等标准中的公开尺寸与参数。"""

# 各物料对应的标准数据源（尺寸参数来自标准公开条款，非商业机密）
STANDARD_SOURCES = {
    "BRG-6205-BLUE": {
        "standard": "GB/T 276-2015",
        "standard_name": "滚动轴承 深沟球轴承 外形尺寸",
        "reference_url": "https://openstd.samr.gov.cn/bzgk/gb/index",
        "wiki_title": "深沟球轴承",
    },
    "SEAL-001": {
        "standard": "HG/T 20606-2009",
        "standard_name": "钢制管法兰用非金属平垫片",
        "reference_url": "https://openstd.samr.gov.cn/",
        "wiki_title": "垫片",
    },
    "PIPE-SS-002": {
        "standard": "GB/T 14976-2012",
        "standard_name": "流体输送用不锈钢无缝钢管",
        "reference_url": "https://openstd.samr.gov.cn/",
        "wiki_title": "无缝钢管",
    },
    "NUT-M8-304": {
        "standard": "GB/T 6170-2015",
        "standard_name": "1型六角螺母",
        "reference_url": "https://openstd.samr.gov.cn/",
        "wiki_title": "螺母",
    },
    "VALVE-SOL-003": {
        "standard": "ISO 5599-1",
        "standard_name": "气动流体动力 阀 安装面",
        "reference_url": "https://www.iso.org/standard/72358.html",
        "wiki_title": "电磁阀",
    },
}


def fetch_brg_6205_blue():
    return {
        "name": "蓝色边缘轴承 6205",
        "usage": "深沟球轴承，适用于减速箱、电机及通用传动机构主轴支撑",
        "safety": "需戴防油手套，禁止与酸性物料同架；安装前确认轴颈公差 k6、座孔公差 H7",
        "spec_table": [
            ["内径 d", "25 mm"],
            ["外径 D", "52 mm"],
            ["宽度 B", "15 mm"],
            ["动载荷 Cr", "14.0 kN"],
            ["静载荷 Cor", "7.8 kN"],
            ["极限转速（脂润滑）", "12000 rpm"],
            ["极限转速（油润滑）", "15000 rpm"],
            ["重量", "约 0.13 kg"],
            ["标准", "GB/T 276-2015 6205"],
            ["数据来源", "GB/T 276-2015 公开尺寸系列"],
        ],
    }


def fetch_seal_001():
    return {
        "name": "法兰密封垫片",
        "usage": "柔性石墨复合垫片，适用于 DN25-PN16 钢制管法兰平面密封",
        "safety": "注意防潮，单独存放，避免挤压变形；安装前清理法兰密封面",
        "spec_table": [
            ["公称通径", "DN25"],
            ["公称压力", "PN16（1.6 MPa）"],
            ["内径", "34 mm"],
            ["外径", "84 mm"],
            ["厚度", "3 mm"],
            ["法兰面类型", "RF（凸面）"],
            ["适用螺栓", "M12 × 4 或 M16 × 4"],
            ["工作温度", "-200 至 450 °C"],
            ["标准", "HG/T 20606-2009"],
            ["数据来源", "HG/T 20606 DN25-PN16 垫片尺寸表"],
        ],
    }


def fetch_pipe_ss_002():
    return {
        "name": "不锈钢短管 DN25",
        "usage": "304 不锈钢无缝钢管，适用于冷却水及低压流体输送管系",
        "safety": "搬运时防止磕碰，端口需加装保护帽；焊接前确认材质 304",
        "spec_table": [
            ["公称直径", "DN25"],
            ["外径", "33.7 mm"],
            ["壁厚", "2.0 mm"],
            ["材质", "304 不锈钢（06Cr19Ni10）"],
            ["长度", "300 mm"],
            ["连接方式", "对焊或卡箍"],
            ["工作压力", "≤ 1.6 MPa"],
            ["标准", "GB/T 14976-2012"],
            ["数据来源", "GB/T 14976 DN25 304 无缝钢管公开尺寸"],
        ],
    }


def fetch_nut_m8_304():
    return {
        "name": "304不锈钢 M8 螺母",
        "usage": "1型六角螺母，通用紧固件，适用于装配线备用件",
        "safety": "保持干燥，与碳钢件分架存放；禁止与强酸同库",
        "spec_table": [
            ["螺纹规格", "M8 × 1.25"],
            ["对边宽度 s", "13 mm"],
            ["高度 m", "6.8 mm"],
            ["材质", "304 不锈钢（A2）"],
            ["强度等级", "A2-70"],
            ["标准", "GB/T 6170-2015 / GB/T 3098.6"],
            ["数据来源", "GB/T 6170 M8 公开尺寸"],
        ],
    }


def fetch_valve_sol_003():
    return {
        "name": "二位五通电磁阀",
        "usage": "二位五通换向阀，适用于气动夹具及自动化控制回路",
        "safety": "通电前检查线圈电压 24V DC，禁止超压测试；气源需过滤减压至 0.8 MPa 以下",
        "spec_table": [
            ["型式", "二位五通（5/2）"],
            ["通径", "G1/4\""],
            ["线圈电压", "24 V DC"],
            ["工作压力", "0.15 至 0.8 MPa"],
            ["响应时间", "≤ 25 ms"],
            ["防护等级", "IP65"],
            ["标准", "ISO 5599-1 / GB/T 14536"],
            ["数据来源", "ISO 5599-1 气动阀通用公开参数"],
        ],
    }


_FETCHERS = {
    "BRG-6205-BLUE": fetch_brg_6205_blue,
    "SEAL-001": fetch_seal_001,
    "PIPE-SS-002": fetch_pipe_ss_002,
    "NUT-M8-304": fetch_nut_m8_304,
    "VALVE-SOL-003": fetch_valve_sol_003,
}


def fetch_from_standard(material_id):
    """从国标/行业标准公开参数获取规格。"""
    fetcher = _FETCHERS.get(material_id)
    if not fetcher:
        return None
    data = fetcher()
    meta = STANDARD_SOURCES.get(material_id, {})
    data["source_standard"] = meta.get("standard", "")
    data["source_name"] = meta.get("standard_name", "")
    data["wiki_title"] = meta.get("wiki_title", "")
    return data


def get_source_info(material_id):
    return STANDARD_SOURCES.get(material_id)
