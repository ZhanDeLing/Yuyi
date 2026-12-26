"""《余忆》桌面版轻量 MVVM 分层包。

分层说明（Model -> ViewModel -> View）：
- Model（公共内核，位于 game/python-packages/ 与 game/）：
    book.json、medical_kb.json、yuyi_core.py、yuyi_med.py
- ViewModel（状态与持久化管家）：
    desktop/viewmodel.py  —— 纯 Python 实现，不依赖 PyQt5，可独立做自动化测试
- Service（音频通道）：
    desktop/audio.py      —— 封装 BGM 循环与音效播放
- View（纯界面展示与交互）：
    desktop/dialogs.py    —— 医学知识、回忆档案、多槽位存读档弹窗
    desktop/stage_view.py —— 16:9 主舞台绘制、3D 拆信动画与键鼠映射
"""
