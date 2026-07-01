# ==================================================
# FILE: main.py
# PROJECT: Maple Ledger Pro - Python Desktop Version
# ==================================================
# 변경/구현 요약
# 1) 기존 웹 사이트의 재화 관리 기능을 Python 데스크톱 프로그램으로 이식했습니다.
# 2) PySide6 기반 GUI를 사용해 카드형 UI, 테이블, 버튼, 다이얼로그를 구성했습니다.
# 3) JSON 파일 불러오기/자동 저장/다른 이름으로 내보내기를 지원합니다.
# 4) 메소/조각 기록 추가, 수정, 삭제, 필터, 정렬, 조각 판매 정산 기능을 구현했습니다.
# 5) Matplotlib 기반 기간별 그래프를 추가했습니다.
# 6) PyInstaller 배포를 고려해 resource_path()로 이미지 경로를 처리했습니다.

from __future__ import annotations

import json
import math
import re
import sys
from dataclasses import dataclass, asdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from PySide6.QtCore import QDate, Qt, QSize
from PySide6.QtGui import QColor, QDragEnterEvent, QDropEvent, QFont, QFontDatabase, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QInputDialog,
    QToolTip,
)
from PySide6.QtCore import QStandardPaths

from matplotlib import font_manager, rcParams
from matplotlib.ticker import FuncFormatter
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure


APP_NAME = "MapleLedgerPro"
APP_TITLE = "🎮 메이플 재화 관리 대시보드"

CATEGORY_MESO = "메소"
CATEGORY_ZOGAK = "조각"
TYPE_INCOME = "수입"
TYPE_EXPENSE = "소모"

MATPLOTLIB_FONT_PROP = None


# ==================================================
# 폰트/렌더링 설정
# ==================================================
def choose_qt_font_family() -> str:
    """현재 PC에 설치된 한글 UI 폰트 중 가장 적절한 폰트를 선택합니다."""
    available_families = set(QFontDatabase.families())
    preferred_families = [
        "Malgun Gothic",
        "맑은 고딕",
        "Noto Sans CJK KR",
        "Noto Sans KR",
        "Pretendard",
        "Apple SD Gothic Neo",
        "Arial",
    ]

    for family in preferred_families:
        if family in available_families:
            return family

    return QApplication.font().family()


def configure_matplotlib_korean_font() -> None:
    """Matplotlib 그래프에서 한글이 깨지지 않도록 한글 폰트를 최대한 강하게 지정합니다."""
    global MATPLOTLIB_FONT_PROP

    rcParams["axes.unicode_minus"] = False
    rcParams["figure.facecolor"] = "#ffffff"
    rcParams["axes.facecolor"] = "#ffffff"
    rcParams["savefig.facecolor"] = "#ffffff"

    windows_font_candidates = [
        Path(r"C:/Windows/Fonts/malgun.ttf"),
        Path(r"C:/Windows/Fonts/malgunbd.ttf"),
        Path(r"C:/Windows/Fonts/NanumGothic.ttf"),
    ]

    for font_path in windows_font_candidates:
        if font_path.exists():
            try:
                font_manager.fontManager.addfont(str(font_path))
            except Exception:
                pass
            MATPLOTLIB_FONT_PROP = font_manager.FontProperties(fname=str(font_path))
            rcParams["font.family"] = MATPLOTLIB_FONT_PROP.get_name()
            return

    available_names = {font.name for font in font_manager.fontManager.ttflist}
    preferred_names = [
        "Malgun Gothic",
        "맑은 고딕",
        "Noto Sans CJK KR",
        "Noto Sans KR",
        "NanumGothic",
        "AppleGothic",
    ]

    for name in preferred_names:
        if name in available_names:
            rcParams["font.family"] = name
            MATPLOTLIB_FONT_PROP = font_manager.FontProperties(family=name)
            return

    MATPLOTLIB_FONT_PROP = None


# ==================================================
# PyInstaller 배포 대응 리소스 경로 함수
# ==================================================
def resource_path(relative_path: str) -> Path:
    """개발 환경과 PyInstaller exe 환경 모두에서 assets 경로를 찾기 위한 함수입니다."""
    if hasattr(sys, "_MEIPASS"):
        base_path = Path(getattr(sys, "_MEIPASS"))
    else:
        base_path = Path(__file__).resolve().parent
    return base_path / relative_path


# ==================================================
# 데이터 모델
# ==================================================
@dataclass
class LedgerRecord:
    date: str
    type: str
    category: str
    amount: int

    @staticmethod
    def from_dict(raw: dict[str, Any]) -> "LedgerRecord":
        """이전 웹 JSON과 새 Python JSON을 모두 읽을 수 있도록 보정합니다."""
        parsed_date = parse_any_date(str(raw.get("date", date.today().isoformat())))
        parsed_type = str(raw.get("type", TYPE_INCOME))
        parsed_category = str(raw.get("category", CATEGORY_MESO))

        if parsed_type not in (TYPE_INCOME, TYPE_EXPENSE):
            parsed_type = TYPE_INCOME
        if parsed_category not in (CATEGORY_MESO, CATEGORY_ZOGAK):
            parsed_category = CATEGORY_MESO

        try:
            parsed_amount = int(float(raw.get("amount", 0)))
        except (TypeError, ValueError):
            parsed_amount = 0

        return LedgerRecord(
            date=parsed_date.isoformat(),
            type=parsed_type,
            category=parsed_category,
            amount=max(0, parsed_amount),
        )


# ==================================================
# 유틸 함수
# ==================================================
def get_app_data_dir() -> Path:
    app_dir_text = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
    app_dir = Path(app_dir_text) if app_dir_text else Path.home() / f".{APP_NAME}"
    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir


def parse_any_date(value: str) -> date:
    """YYYY-MM-DD, 2026. 7. 1. 같은 날짜 문자열을 최대한 안전하게 date로 변환합니다."""
    value = value.strip()

    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        pass

    numbers = re.findall(r"\d+", value)
    if len(numbers) >= 3:
        y, m, d = numbers[0], numbers[1], numbers[2]
        try:
            return date(int(y), int(m), int(d))
        except ValueError:
            pass

    return date.today()


def format_korean_unit(num: int | float, category: str) -> str:
    if not num or num <= 0:
        return ""

    num = int(num)

    if category == CATEGORY_ZOGAK:
        return f"({num:,} 개)"

    result: list[str] = []
    jo = num // 1_000_000_000_000
    eok = (num % 1_000_000_000_000) // 100_000_000
    man = (num % 100_000_000) // 10_000
    won = num % 10_000

    if jo > 0:
        result.append(f"{jo}조")
    if eok > 0:
        result.append(f"{eok}억")
    if man > 0:
        result.append(f"{man}만")
    if won > 0 and not result:
        result.append(f"{won}")

    return f"({' '.join(result)} 메소)" if result else ""


def format_compact_korean_number(value: int | float, suffix: str = "") -> str:
    """그래프 축에 사용할 짧은 한글 단위 표기입니다.

    변경 이유:
    - 5,000,000,000,000처럼 큰 메소 값이 그래프 Y축에 그대로 표시되면
      왼쪽 축 글자가 길어져 그래프가 밀리거나 잘려 보입니다.
    - 축에는 5조, 1.2억처럼 짧게 표시하고, 정확한 값은 호버 툴팁에서 보여줍니다.
    """
    try:
        numeric_value = float(value)
    except (TypeError, ValueError):
        return f"0{suffix}"

    if numeric_value == 0:
        return f"0{suffix}"

    sign = "-" if numeric_value < 0 else ""
    numeric_value = abs(numeric_value)

    units = [
        (1_000_000_000_000, "조"),
        (100_000_000, "억"),
        (10_000, "만"),
    ]

    for unit_value, unit_name in units:
        if numeric_value >= unit_value:
            scaled_value = numeric_value / unit_value
            if scaled_value >= 100 or scaled_value.is_integer():
                text_value = f"{scaled_value:,.0f}"
            elif scaled_value >= 10:
                text_value = f"{scaled_value:,.1f}".rstrip("0").rstrip(".")
            else:
                text_value = f"{scaled_value:,.2f}".rstrip("0").rstrip(".")
            return f"{sign}{text_value}{unit_name}{suffix}"

    return f"{sign}{numeric_value:,.0f}{suffix}"


def format_compact_meso_axis(value: int | float, _position=None) -> str:
    return format_compact_korean_number(value)


def signed_amount(record: LedgerRecord) -> int:
    return -record.amount if record.type == TYPE_EXPENSE else record.amount


def make_button(text: str, object_name: str = "PrimaryButton") -> QPushButton:
    button = QPushButton(text)
    button.setObjectName(object_name)
    button.setCursor(Qt.PointingHandCursor)
    # 변경: Windows 기본 포커스 테두리/점선 때문에 버튼이 깨져 보이는 문제를 줄입니다.
    button.setFocusPolicy(Qt.NoFocus)
    return button


def make_action_button(text: str, object_name: str) -> QPushButton:
    """테이블 안에서 잘리지 않는 고정 크기 액션 버튼을 만듭니다."""
    button = make_button(text, object_name)
    # 변경: 판매 버튼이 오른쪽에서 살짝 잘리는 문제를 줄이기 위해 버튼 크기를 명확히 고정합니다.
    button.setFixedSize(56, 28)
    return button


class FlatComboBox(QComboBox):
    """Windows 기본 콤보박스 드롭다운 영역이 투박하게 보이지 않도록 직접 그리는 콤보박스입니다.

    변경 이유:
    - 단순 QSS만으로 Windows 기본 드롭다운 버튼을 완전히 없애기 어렵습니다.
    - 하지만 직접 그릴 때 텍스트 영역을 너무 좁게 잡으면 '수입'이 '수'처럼 잘립니다.
    - 그래서 sizeHint/minimumSizeHint로 필요한 폭을 계산하고, paintEvent도 넉넉한 텍스트 영역을 사용합니다.
    """

    def _required_width(self) -> int:
        longest_text_width = 0
        metrics = self.fontMetrics()
        for index in range(self.count()):
            longest_text_width = max(longest_text_width, metrics.horizontalAdvance(self.itemText(index)))
        longest_text_width = max(longest_text_width, metrics.horizontalAdvance(self.currentText()))
        return longest_text_width + 58

    def sizeHint(self) -> QSize:
        base_size = super().sizeHint()
        return QSize(max(base_size.width(), self._required_width()), max(base_size.height(), 40))

    def minimumSizeHint(self) -> QSize:
        base_size = super().minimumSizeHint()
        return QSize(max(base_size.width(), self._required_width()), max(base_size.height(), 40))

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        rect = self.rect().adjusted(1, 1, -1, -1)
        border_color = QColor("#6366f1") if self.hasFocus() else QColor("#d8e1ee")
        text_color = QColor("#1e293b") if self.isEnabled() else QColor("#94a3b8")

        painter.setPen(QPen(border_color, 1))
        painter.setBrush(QColor("#ffffff"))
        painter.drawRoundedRect(rect, 10, 10)

        # 변경: 오른쪽 화살표 영역을 제외하되 텍스트 영역을 넉넉히 확보합니다.
        text_rect = self.rect().adjusted(12, 0, -26, 0)
        painter.setPen(text_color)
        painter.setFont(self.font())
        painter.drawText(text_rect, Qt.AlignLeft | Qt.AlignVCenter, self.currentText())

        center_x = self.width() - 16
        center_y = self.height() // 2
        painter.setPen(QPen(QColor("#64748b"), 2))
        painter.drawLine(center_x - 4, center_y - 2, center_x, center_y + 2)
        painter.drawLine(center_x, center_y + 2, center_x + 4, center_y - 2)


class FlatDateEdit(QDateEdit):
    """Windows 기본 날짜 선택 버튼을 숨기고 같은 스타일로 직접 그리는 날짜 입력 위젯입니다."""

    def _required_width(self) -> int:
        return self.fontMetrics().horizontalAdvance(self.date().toString(self.displayFormat())) + 58

    def sizeHint(self) -> QSize:
        base_size = super().sizeHint()
        return QSize(max(base_size.width(), self._required_width()), max(base_size.height(), 40))

    def minimumSizeHint(self) -> QSize:
        base_size = super().minimumSizeHint()
        return QSize(max(base_size.width(), self._required_width()), max(base_size.height(), 40))

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        rect = self.rect().adjusted(1, 1, -1, -1)
        border_color = QColor("#6366f1") if self.hasFocus() else QColor("#d8e1ee")
        text_color = QColor("#1e293b") if self.isEnabled() else QColor("#94a3b8")

        painter.setPen(QPen(border_color, 1))
        painter.setBrush(QColor("#ffffff"))
        painter.drawRoundedRect(rect, 10, 10)

        text_rect = self.rect().adjusted(12, 0, -26, 0)
        painter.setPen(text_color)
        painter.setFont(self.font())
        painter.drawText(text_rect, Qt.AlignLeft | Qt.AlignVCenter, self.date().toString(self.displayFormat()))

        center_x = self.width() - 16
        center_y = self.height() // 2
        painter.setPen(QPen(QColor("#64748b"), 2))
        painter.drawLine(center_x - 4, center_y - 2, center_x, center_y + 2)
        painter.drawLine(center_x, center_y + 2, center_x + 4, center_y - 2)


def make_card() -> QFrame:
    card = QFrame()
    card.setObjectName("Card")
    card.setFrameShape(QFrame.NoFrame)
    return card


def create_readonly_item(text: str, align: Qt.AlignmentFlag | Qt.Alignment = Qt.AlignLeft | Qt.AlignVCenter) -> QTableWidgetItem:
    item = QTableWidgetItem(text)
    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
    item.setTextAlignment(align)
    return item


# ==================================================
# 수정 다이얼로그
# ==================================================
class EditRecordDialog(QDialog):
    def __init__(self, record: LedgerRecord, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle("기록 수정")
        self.setMinimumWidth(360)
        self.result_record: Optional[LedgerRecord] = None

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        title = QLabel("✏️ 기록 수정")
        title.setObjectName("DialogTitle")
        layout.addWidget(title)

        self.date_edit = FlatDateEdit()
        parsed = parse_any_date(record.date)
        self.date_edit.setDate(QDate(parsed.year, parsed.month, parsed.day))
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_edit.setMinimumWidth(126)
        self.date_edit.setFixedHeight(40)

        self.type_combo = FlatComboBox()
        self.type_combo.addItems([TYPE_INCOME, TYPE_EXPENSE])
        self.type_combo.setMinimumWidth(94)
        self.type_combo.setFixedHeight(40)
        self.type_combo.setCurrentText(record.type)

        self.category_combo = FlatComboBox()
        self.category_combo.addItems([CATEGORY_MESO, CATEGORY_ZOGAK])
        self.category_combo.setMinimumWidth(94)
        self.category_combo.setFixedHeight(40)
        self.category_combo.setCurrentText(record.category)

        self.amount_input = QLineEdit(str(record.amount))
        self.amount_input.setPlaceholderText("수량 입력")
        self.amount_unit = QLabel(format_korean_unit(record.amount, record.category))
        self.amount_unit.setObjectName("HintText")

        form = QGridLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)
        form.addWidget(QLabel("날짜"), 0, 0)
        form.addWidget(self.date_edit, 0, 1)
        form.addWidget(QLabel("구분"), 1, 0)
        form.addWidget(self.type_combo, 1, 1)
        form.addWidget(QLabel("항목"), 2, 0)
        form.addWidget(self.category_combo, 2, 1)
        form.addWidget(QLabel("수량"), 3, 0)
        form.addWidget(self.amount_input, 3, 1)
        form.addWidget(self.amount_unit, 4, 1)
        layout.addLayout(form)

        button_row = QHBoxLayout()
        button_row.addStretch()
        cancel_btn = make_button("취소", "GrayButton")
        save_btn = make_button("저장", "GreenButton")
        button_row.addWidget(cancel_btn)
        button_row.addWidget(save_btn)
        layout.addLayout(button_row)

        self.amount_input.textChanged.connect(self.update_amount_unit)
        self.category_combo.currentTextChanged.connect(self.update_amount_unit)
        cancel_btn.clicked.connect(self.reject)
        save_btn.clicked.connect(self.on_save)

    def update_amount_unit(self) -> None:
        try:
            value = int(float(self.amount_input.text() or 0))
        except ValueError:
            value = 0
        self.amount_unit.setText(format_korean_unit(value, self.category_combo.currentText()))

    def on_save(self) -> None:
        try:
            amount = int(float(self.amount_input.text()))
        except ValueError:
            QMessageBox.warning(self, "입력 오류", "올바른 수량을 입력해 주세요.")
            return

        if amount <= 0:
            QMessageBox.warning(self, "입력 오류", "수량은 1 이상이어야 합니다.")
            return

        qdate = self.date_edit.date()
        self.result_record = LedgerRecord(
            date=date(qdate.year(), qdate.month(), qdate.day()).isoformat(),
            type=self.type_combo.currentText(),
            category=self.category_combo.currentText(),
            amount=amount,
        )
        self.accept()


# ==================================================
# 그래프 위젯
# ==================================================
class LedgerChart(QWidget):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)

        # 변경: tight_layout은 툴팁/범례가 생길 때 그래프 크기가 흔들릴 수 있어 사용하지 않습니다.
        self.figure = Figure(figsize=(6.0, 2.6), facecolor="#ffffff")
        self.canvas = FigureCanvas(self.figure)
        self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self._hover_points: list[dict[str, Any]] = []
        self._last_tooltip_index: Optional[int] = None
        self.canvas.mpl_connect("motion_notify_event", self._on_hover)
        self.canvas.mpl_connect("figure_leave_event", self._hide_hover_tooltip)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.canvas)

    def _apply_korean_font_to_axes(self, ax) -> None:
        if MATPLOTLIB_FONT_PROP is None:
            return
        for label in ax.get_xticklabels() + ax.get_yticklabels():
            label.set_fontproperties(MATPLOTLIB_FONT_PROP)

    def _apply_korean_font_to_legend(self, legend) -> None:
        if MATPLOTLIB_FONT_PROP is None or legend is None:
            return
        for text_item in legend.get_texts():
            text_item.set_fontproperties(MATPLOTLIB_FONT_PROP)

    def _format_hover_text(self, point: dict[str, Any]) -> str:
        meso_compact = format_compact_korean_number(point["meso"], " 메소")
        if point["use_calc"]:
            return (
                f'{point["label"]}\n'
                f'통합 순수익: {point["meso"]:,} 메소\n'
                f'({meso_compact})'
            )

        return (
            f'{point["label"]}\n'
            f'메소 변동량: {point["meso"]:,} 메소\n'
            f'({meso_compact})\n'
            f'조각 변동량: {point["zogak"]:,} 개'
        )

    def _on_hover(self, event) -> None:
        if event.inaxes is None or event.xdata is None or not self._hover_points:
            self._hide_hover_tooltip(event)
            return

        nearest_index = min(
            range(len(self._hover_points)),
            key=lambda i: abs(event.xdata - self._hover_points[i]["x"]),
        )

        if abs(event.xdata - self._hover_points[nearest_index]["x"]) > 0.45:
            self._hide_hover_tooltip(event)
            return

        if self._last_tooltip_index == nearest_index:
            return

        self._last_tooltip_index = nearest_index
        global_pos = self.canvas.mapToGlobal(event.guiEvent.pos())
        QToolTip.showText(global_pos, self._format_hover_text(self._hover_points[nearest_index]), self.canvas)

    def _hide_hover_tooltip(self, event=None) -> None:
        self._last_tooltip_index = None
        QToolTip.hideText()

    def update_chart(self, records: list[LedgerRecord], days: int, use_zogak_calc: bool, price_per_zogak: int) -> None:
        self.figure.clear()
        self.figure.subplots_adjust(left=0.10, right=0.88, top=0.83, bottom=0.22)

        ax = self.figure.add_subplot(111)
        self._hover_points.clear()
        self._last_tooltip_index = None

        step = 1 if days == 7 else 3 if days == 30 else 6
        labels: list[str] = []
        meso_values: list[int] = []
        zogak_values: list[int] = []

        today = date.today()

        for i in range(days, -1, -step):
            start_date = today - timedelta(days=i)
            end_date = start_date + timedelta(days=step)

            labels.append(start_date.strftime("%m-%d"))

            filtered = [
                record
                for record in records
                if start_date <= parse_any_date(record.date) < end_date
            ]

            daily_meso = sum(signed_amount(record) for record in filtered if record.category == CATEGORY_MESO)
            daily_zogak = sum(signed_amount(record) for record in filtered if record.category == CATEGORY_ZOGAK)

            meso_values.append(daily_meso + daily_zogak * price_per_zogak if use_zogak_calc else daily_meso)
            zogak_values.append(daily_zogak)

        x = list(range(len(labels)))
        for index, label in enumerate(labels):
            self._hover_points.append(
                {
                    "x": x[index],
                    "label": label,
                    "meso": meso_values[index],
                    "zogak": zogak_values[index],
                    "use_calc": use_zogak_calc,
                }
            )

        ax.bar(
            x,
            meso_values,
            label="통합 순수익" if use_zogak_calc else "메소 변동량",
            color="#6366f1" if not use_zogak_calc else "#8b5cf6",
            width=0.58,
            edgecolor="none",
            alpha=0.9,
        )

        if MATPLOTLIB_FONT_PROP is not None:
            ax.set_ylabel("메소", color="#334155", fontproperties=MATPLOTLIB_FONT_PROP)
        else:
            ax.set_ylabel("메소", color="#334155")

        ax.set_xticks(x)
        ax.set_xticklabels(labels, rotation=0, color="#334155")
        ax.tick_params(axis="y", colors="#334155", labelsize=8)
        ax.tick_params(axis="x", colors="#334155", labelsize=8)
        ax.yaxis.set_major_formatter(FuncFormatter(format_compact_meso_axis))
        ax.grid(axis="y", alpha=0.18, linewidth=0.8)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#cbd5e1")
        ax.spines["bottom"].set_color("#cbd5e1")

        if not use_zogak_calc:
            ax2 = ax.twinx()
            ax2.plot(
                x,
                zogak_values,
                marker="o",
                color="#0ea5e9",
                linewidth=2.0,
                markersize=4.0,
                label="조각 변동량",
            )

            if MATPLOTLIB_FONT_PROP is not None:
                ax2.set_ylabel("조각", color="#334155", fontproperties=MATPLOTLIB_FONT_PROP)
            else:
                ax2.set_ylabel("조각", color="#334155")

            ax2.tick_params(axis="y", colors="#334155", labelsize=8)
            ax2.spines["top"].set_visible(False)
            ax2.spines["left"].set_visible(False)
            ax2.spines["right"].set_color("#cbd5e1")

            lines, labels_left = ax.get_legend_handles_labels()
            lines2, labels_right = ax2.get_legend_handles_labels()
            legend = ax.legend(lines + lines2, labels_left + labels_right, loc="upper left", frameon=True, fontsize=8)
            self._apply_korean_font_to_axes(ax2)
        else:
            legend = ax.legend(loc="upper left", frameon=True, fontsize=8)

        legend.get_frame().set_facecolor("#ffffff")
        legend.get_frame().set_edgecolor("#e2e8f0")
        legend.get_frame().set_linewidth(0.8)

        self._apply_korean_font_to_axes(ax)
        self._apply_korean_font_to_legend(legend)

        if MATPLOTLIB_FONT_PROP is not None:
            ax.set_title(
                f"최근 {days}일 분석",
                color="#0f172a",
                pad=10,
                fontweight="bold",
                fontproperties=MATPLOTLIB_FONT_PROP,
            )
        else:
            ax.set_title(f"최근 {days}일 분석", color="#0f172a", pad=10, fontweight="bold")

        self.canvas.draw_idle()


# ==================================================
# 메인 윈도우
# ==================================================
class MapleLedgerWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.setMinimumSize(1180, 760)
        self.setAcceptDrops(True)

        self.records: list[LedgerRecord] = []
        self.current_file_path: Optional[Path] = None
        self.app_data_dir = get_app_data_dir()
        self.settings_path = self.app_data_dir / "settings.json"
        self.autosave_path = self.app_data_dir / "autosave.json"

        self.meso_icon = QIcon(str(resource_path("assets/Meso.png")))
        self.zogak_icon = QIcon(str(resource_path("assets/Pice of Erda.png")))

        self.setup_ui()
        self.apply_styles()
        self.load_last_session()
        self.refresh_all()

    # --------------------------------------------------
    # UI 구성
    # --------------------------------------------------
    def setup_ui(self) -> None:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setObjectName("RootScroll")

        root = QWidget()
        root.setObjectName("Root")
        self.root_layout = QVBoxLayout(root)
        # 변경: 한 화면에 들어오도록 전체 여백과 카드 간격을 줄였습니다.
        self.root_layout.setContentsMargins(18, 14, 18, 14)
        self.root_layout.setSpacing(10)

        header = QLabel(APP_TITLE)
        header.setObjectName("MainTitle")
        self.root_layout.addWidget(header)

        self.create_file_card()
        self.create_insert_card()
        self.create_total_card()

        # 변경: 기록 목록과 그래프를 세로로 쌓지 않고 가로 2열로 배치합니다.
        # 왼쪽은 기록 목록, 오른쪽은 기간별 분석입니다.
        self.content_row = QHBoxLayout()
        self.content_row.setSpacing(10)
        self.root_layout.addLayout(self.content_row, 1)

        self.create_table_card()
        self.create_chart_card()

        scroll.setWidget(root)
        self.setCentralWidget(scroll)

    def create_file_card(self) -> None:
        card = make_card()
        layout = QVBoxLayout(card)
        layout.setSpacing(6)

        row = QHBoxLayout()
        row.setSpacing(8)

        self.load_btn = make_button("📁 JSON 불러오기", "PrimaryButton")
        self.save_btn = make_button("💾 현재 파일 저장", "GreenButton")
        self.export_btn = make_button("📤 다른 이름으로 내보내기", "PurpleButton")
        self.file_name_label = QLabel("현재 파일: 없음 / 자동 임시 저장만 사용 중")
        self.file_name_label.setObjectName("FileNameText")

        row.addWidget(self.load_btn)
        row.addWidget(self.save_btn)
        row.addWidget(self.export_btn)
        row.addWidget(self.file_name_label, 1)
        layout.addLayout(row)

        guide = QLabel("💡 JSON 파일 Drag & Drop 지원 / 수정 후 자동 저장")
        guide.setObjectName("GuideText")
        layout.addWidget(guide)

        self.load_btn.clicked.connect(self.load_json_dialog)
        self.save_btn.clicked.connect(self.save_current_file)
        self.export_btn.clicked.connect(self.export_json_dialog)

        self.root_layout.addWidget(card)

    def create_insert_card(self) -> None:
        card = make_card()
        layout = QHBoxLayout(card)
        layout.setSpacing(8)

        self.date_input = FlatDateEdit()
        self.date_input.setDate(QDate.currentDate())
        self.date_input.setDisplayFormat("yyyy-MM-dd")
        self.date_input.setMinimumWidth(126)
        self.date_input.setFixedHeight(40)
        self.date_input.setCalendarPopup(True)

        self.type_combo = FlatComboBox()
        self.type_combo.addItems([TYPE_INCOME, TYPE_EXPENSE])
        self.type_combo.setMinimumWidth(94)
        self.type_combo.setFixedHeight(40)

        self.category_combo = FlatComboBox()
        self.category_combo.addItems([CATEGORY_MESO, CATEGORY_ZOGAK])
        self.category_combo.setMinimumWidth(94)
        self.category_combo.setFixedHeight(40)

        self.amount_input = QLineEdit()
        self.amount_input.setPlaceholderText("수량 입력")
        self.amount_input.setMinimumWidth(220)

        self.amount_unit_label = QLabel("")
        self.amount_unit_label.setObjectName("AmountUnitText")
        self.amount_unit_label.setMinimumWidth(120)

        self.add_btn = make_button("기록 추가", "PrimaryButton")

        layout.addWidget(self.date_input)
        layout.addWidget(self.type_combo)
        layout.addWidget(self.category_combo)
        layout.addWidget(self.amount_input)
        layout.addWidget(self.amount_unit_label)
        layout.addStretch()
        layout.addWidget(self.add_btn)

        self.amount_input.textChanged.connect(self.update_amount_unit_display)
        self.category_combo.currentTextChanged.connect(self.update_amount_unit_display)
        self.add_btn.clicked.connect(self.add_record)

        self.root_layout.addWidget(card)

    def create_total_card(self) -> None:
        card = make_card()
        card.setObjectName("TotalCard")
        layout = QVBoxLayout(card)
        layout.setSpacing(6)

        title = QLabel("📈 수익 관리 (환산 적용)")
        title.setObjectName("TotalTitle")
        layout.addWidget(title)

        self.total_label = QLabel("총 보유량: 메소 0 / 조각 0")
        self.total_label.setObjectName("TotalText")
        layout.addWidget(self.total_label)

        row = QHBoxLayout()
        self.price_input = QLineEdit()
        self.price_input.setPlaceholderText("현재 조각당 메소 가격")
        self.price_input.setMaximumWidth(260)
        self.calc_btn = make_button("조각값 적용하기", "WhiteButton")
        row.addWidget(self.price_input)
        row.addWidget(self.calc_btn)
        row.addStretch()
        layout.addLayout(row)

        self.total_profit_label = QLabel("통합 예상 수익: 0 메소")
        self.total_profit_label.setObjectName("ProfitText")
        layout.addWidget(self.total_profit_label)

        self.price_input.textChanged.connect(self.refresh_all)
        self.calc_btn.clicked.connect(self.refresh_all)

        self.root_layout.addWidget(card)

    def create_table_card(self) -> None:
        card = make_card()
        layout = QVBoxLayout(card)
        layout.setSpacing(12)

        top_row = QHBoxLayout()
        title = QLabel("기록 목록")
        title.setObjectName("SectionTitle")

        self.filter_combo = FlatComboBox()
        self.filter_combo.addItems(["전체", CATEGORY_MESO, CATEGORY_ZOGAK])
        self.filter_combo.setMinimumWidth(100)
        self.filter_combo.setFixedHeight(40)

        self.sort_combo = FlatComboBox()
        self.sort_combo.addItems(["최신순", "금액높은순", "금액낮은순"])
        self.sort_combo.setMinimumWidth(120)
        self.sort_combo.setFixedHeight(40)

        top_row.addWidget(title)
        top_row.addStretch()
        top_row.addWidget(self.filter_combo)
        top_row.addWidget(self.sort_combo)
        layout.addLayout(top_row)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["날짜", "구분", "항목", "금액", "관리"])
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(52)
        self.table.setIconSize(QSize(18, 18))
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setMinimumHeight(270)
        # 변경: 항목 칸이 지나치게 넓어 보였기 때문에 고정 폭으로 줄이고,
        # 금액/관리 칸이 더 넉넉하게 보이도록 비율을 재조정했습니다.
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 92)
        self.table.setColumnWidth(1, 58)
        self.table.setColumnWidth(2, 150)
        self.table.setColumnWidth(4, 214)
        layout.addWidget(self.table)

        self.filter_combo.currentTextChanged.connect(self.render_table)
        self.sort_combo.currentTextChanged.connect(self.render_table)

        self.content_row.addWidget(card, 3)

    def create_chart_card(self) -> None:
        card = make_card()
        layout = QVBoxLayout(card)
        layout.setSpacing(12)

        top_row = QHBoxLayout()
        title = QLabel("기간별 분석")
        title.setObjectName("SectionTitle")

        self.period_combo = FlatComboBox()
        self.period_combo.addItem("1주일", 7)
        self.period_combo.addItem("1개월", 30)
        self.period_combo.addItem("3개월", 90)
        self.period_combo.setMinimumWidth(100)
        self.period_combo.setFixedHeight(40)

        self.use_zogak_calc_checkbox = QCheckBox("조각값 계산 포함")
        self.graph_btn = make_button("그래프 갱신", "PrimaryButton")

        top_row.addWidget(title)
        top_row.addStretch()
        top_row.addWidget(self.period_combo)
        top_row.addWidget(self.use_zogak_calc_checkbox)
        top_row.addWidget(self.graph_btn)
        layout.addLayout(top_row)

        self.chart = LedgerChart()
        self.chart.setMinimumHeight(270)
        layout.addWidget(self.chart)

        self.period_combo.currentIndexChanged.connect(self.update_graph)
        self.use_zogak_calc_checkbox.stateChanged.connect(self.update_graph)
        self.graph_btn.clicked.connect(self.update_graph)

        self.content_row.addWidget(card, 2)

    # --------------------------------------------------
    # 스타일
    # --------------------------------------------------
    def apply_styles(self) -> None:
        QApplication.instance().setFont(QFont(choose_qt_font_family(), 9))

        self.setStyleSheet(
            """
            QWidget#Root {
                background: #f8fafc;
                color: #1e293b;
            }
            QScrollArea#RootScroll {
                border: none;
                background: #f8fafc;
            }
            QLabel#MainTitle {
                font-size: 18px;
                font-weight: 800;
                color: #111827;
                margin-bottom: 4px;
            }
            QLabel#SectionTitle {
                font-size: 16px;
                font-weight: 800;
                color: #0f172a;
            }
            QLabel#DialogTitle {
                font-size: 20px;
                font-weight: 800;
                color: #111827;
            }
            QLabel#GuideText, QLabel#FileNameText {
                color: #64748b;
                font-size: 12px;
                font-weight: 500;
            }
            QLabel#AmountUnitText, QLabel#HintText {
                color: #4f46e5;
                font-size: 13px;
                font-weight: 700;
            }
            QFrame#Card {
                background: #ffffff;
                border-radius: 12px;
                border: 1px solid #e5e7eb;
            }
            QFrame#TotalCard {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                            stop:0 #6366f1, stop:1 #a855f7);
                border-radius: 12px;
                border: none;
            }
            QLabel#TotalTitle {
                color: white;
                font-size: 16px;
                font-weight: 800;
            }
            QLabel#TotalText {
                color: white;
                font-size: 15px;
                font-weight: 600;
            }
            QLabel#ProfitText {
                color: white;
                font-size: 18px;
                font-weight: 900;
            }
            QLineEdit, QComboBox, QDateEdit {
                background: white;
                border: 1px solid #cbd5e1;
                border-radius: 8px;
                padding: 8px 10px;
                min-height: 24px;
                color: #1e293b;
            }
            QLineEdit:focus, QComboBox:focus, QDateEdit:focus {
                border: 1px solid #6366f1;
            }
            QPushButton {
                border: none;
                border-radius: 8px;
                padding: 8px 14px;
                font-weight: 800;
                color: white;
            }
            QPushButton#PrimaryButton {
                background: #6366f1;
            }
            QPushButton#PrimaryButton:hover {
                background: #4f46e5;
            }
            QPushButton#GreenButton {
                background: #10b981;
            }
            QPushButton#GreenButton:hover {
                background: #059669;
            }
            QPushButton#PurpleButton {
                background: #8b5cf6;
            }
            QPushButton#PurpleButton:hover {
                background: #7c3aed;
            }
            QPushButton#OrangeButton {
                background: #f59e0b;
            }
            QPushButton#OrangeButton:hover {
                background: #d97706;
            }
            QPushButton#RedButton {
                background: #ef4444;
            }
            QPushButton#RedButton:hover {
                background: #dc2626;
            }
            QPushButton#GrayButton {
                background: #64748b;
            }
            QPushButton#GrayButton:hover {
                background: #475569;
            }
            QPushButton#WhiteButton {
                background: white;
                color: #6366f1;
            }
            QPushButton#WhiteButton:hover {
                background: #eef2ff;
            }
            QPushButton#ActionEditButton, QPushButton#ActionDeleteButton, QPushButton#ActionSellButton {
                border-radius: 7px;
                padding: 0px;
                min-height: 28px;
                max-height: 28px;
                min-width: 56px;
                max-width: 56px;
                font-size: 11px;
                font-weight: 700;
            }
            QPushButton#ActionEditButton {
                background: #fff7ed;
                color: #c2410c;
                border: 1px solid #fdba74;
            }
            QPushButton#ActionEditButton:hover {
                background: #ffedd5;
            }
            QPushButton#ActionDeleteButton {
                background: #fef2f2;
                color: #b91c1c;
                border: 1px solid #fca5a5;
            }
            QPushButton#ActionDeleteButton:hover {
                background: #fee2e2;
            }
            QPushButton#ActionSellButton {
                background: #ecfdf5;
                color: #047857;
                border: 1px solid #86efac;
            }
            QPushButton#ActionSellButton:hover {
                background: #d1fae5;
            }

            QMessageBox {
                background: #ffffff;
            }
            QMessageBox QLabel {
                color: #0f172a;
                font-size: 13px;
                font-weight: 500;
            }
            QMessageBox QPushButton {
                background: #f8fafc;
                color: #1e293b;
                border: 1px solid #cbd5e1;
                border-radius: 8px;
                padding: 7px 18px;
                min-width: 72px;
                min-height: 28px;
                font-weight: 800;
            }
            QMessageBox QPushButton:hover {
                background: #eef2ff;
                border: 1px solid #a5b4fc;
                color: #3730a3;
            }

            QTableWidget {
                background: white;
                alternate-background-color: #f8fafc;
                border: 1px solid #e5e7eb;
                border-radius: 12px;
                selection-background-color: #eef2ff;
                selection-color: #1e293b;
            }
            QHeaderView::section {
                background: #f1f5f9;
                color: #334155;
                border: none;
                border-bottom: 1px solid #e2e8f0;
                padding: 7px;
                font-weight: 800;
            }
            QTableWidget::item {
                padding: 5px;
                border-bottom: 1px solid #e2e8f0;
            }
            QCheckBox {
                font-weight: 700;
                color: #334155;
            }
            """
        )

    # --------------------------------------------------
    # 파일 저장/불러오기
    # --------------------------------------------------
    def load_last_session(self) -> None:
        settings = self.read_settings()
        last_file = settings.get("last_file")

        if last_file and Path(last_file).exists():
            try:
                self.load_json_file(Path(last_file), show_message=False)
                return
            except Exception:
                pass

        if self.autosave_path.exists():
            try:
                self.records = self.read_records_from_file(self.autosave_path)
            except Exception:
                self.records = []

    def read_settings(self) -> dict[str, Any]:
        if not self.settings_path.exists():
            return {}
        try:
            return json.loads(self.settings_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}

    def write_settings(self) -> None:
        data = {
            "last_file": str(self.current_file_path) if self.current_file_path else "",
        }
        self.settings_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def read_records_from_file(self, path: Path) -> list[LedgerRecord]:
        raw_text = path.read_text(encoding="utf-8")
        raw_data = json.loads(raw_text)

        if not isinstance(raw_data, list):
            raise ValueError("JSON 최상위 구조는 배열이어야 합니다.")

        return [LedgerRecord.from_dict(item) for item in raw_data if isinstance(item, dict)]

    def write_records_to_file(self, path: Path) -> None:
        raw_data = [asdict(record) for record in self.records]
        path.write_text(json.dumps(raw_data, ensure_ascii=False, indent=2), encoding="utf-8")

    def save_autosave(self) -> None:
        try:
            self.write_records_to_file(self.autosave_path)
        except Exception:
            pass

    def load_json_dialog(self) -> None:
        file_name, _ = QFileDialog.getOpenFileName(
            self,
            "가계부 JSON 파일 불러오기",
            str(Path.home()),
            "JSON Files (*.json);;All Files (*)",
        )
        if not file_name:
            return
        self.load_json_file(Path(file_name), show_message=True)

    def load_json_file(self, path: Path, show_message: bool = True) -> None:
        try:
            self.records = self.read_records_from_file(path)
            self.current_file_path = path
            self.write_settings()
            self.refresh_all()
            if show_message:
                QMessageBox.information(self, "불러오기 완료", f"JSON 파일을 불러왔습니다.\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "불러오기 실패", f"JSON 파일을 읽지 못했습니다.\n\n{exc}")

    def save_current_file(self) -> None:
        if self.current_file_path is None:
            self.export_json_dialog()
            return

        try:
            self.write_records_to_file(self.current_file_path)
            self.save_autosave()
            QMessageBox.information(self, "저장 완료", f"현재 파일에 저장했습니다.\n{self.current_file_path}")
        except Exception as exc:
            QMessageBox.critical(self, "저장 실패", f"파일을 저장하지 못했습니다.\n\n{exc}")

    def export_json_dialog(self) -> None:
        file_name, _ = QFileDialog.getSaveFileName(
            self,
            "다른 이름으로 내보내기",
            str(Path.home() / "메이플_가계부.json"),
            "JSON Files (*.json);;All Files (*)",
        )
        if not file_name:
            return

        path = Path(file_name)
        if path.suffix.lower() != ".json":
            path = path.with_suffix(".json")

        try:
            self.write_records_to_file(path)
            self.current_file_path = path
            self.write_settings()
            self.refresh_file_label()
            QMessageBox.information(self, "내보내기 완료", f"JSON 파일로 저장했습니다.\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "내보내기 실패", f"파일을 저장하지 못했습니다.\n\n{exc}")

    def auto_save_after_change(self) -> None:
        self.save_autosave()
        if self.current_file_path is not None:
            try:
                self.write_records_to_file(self.current_file_path)
            except Exception:
                QMessageBox.warning(
                    self,
                    "자동 저장 실패",
                    "현재 연결된 JSON 파일에 자동 저장하지 못했습니다.\n다른 이름으로 내보내기를 사용해 주세요.",
                )

    # --------------------------------------------------
    # 드래그 앤 드롭
    # --------------------------------------------------
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            first_url = event.mimeData().urls()[0]
            if first_url.toLocalFile().lower().endswith(".json"):
                event.acceptProposedAction()
                return
        event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        urls = event.mimeData().urls()
        if not urls:
            return

        path = Path(urls[0].toLocalFile())
        if path.suffix.lower() != ".json":
            QMessageBox.warning(self, "파일 형식 오류", "JSON 파일만 불러올 수 있습니다.")
            return

        self.load_json_file(path, show_message=True)

    # --------------------------------------------------
    # 데이터 처리
    # --------------------------------------------------
    def add_record(self) -> None:
        try:
            amount = int(float(self.amount_input.text()))
        except ValueError:
            QMessageBox.warning(self, "입력 오류", "수량을 입력해 주세요.")
            return

        if amount <= 0:
            QMessageBox.warning(self, "입력 오류", "수량은 1 이상이어야 합니다.")
            return

        qdate = self.date_input.date()
        record = LedgerRecord(
            date=date(qdate.year(), qdate.month(), qdate.day()).isoformat(),
            type=self.type_combo.currentText(),
            category=self.category_combo.currentText(),
            amount=amount,
        )
        self.records.append(record)
        self.amount_input.clear()
        self.amount_unit_label.clear()
        self.refresh_all()
        self.auto_save_after_change()

    def edit_record(self, original_index: int) -> None:
        if not (0 <= original_index < len(self.records)):
            return

        dialog = EditRecordDialog(self.records[original_index], self)
        if dialog.exec() == QDialog.Accepted and dialog.result_record is not None:
            self.records[original_index] = dialog.result_record
            self.refresh_all()
            self.auto_save_after_change()

    def delete_record(self, original_index: int) -> None:
        if not (0 <= original_index < len(self.records)):
            return

        # 변경: 기본 Yes/No 버튼이 전역 버튼 스타일과 섞여 희미하게 보이는 문제를 피하기 위해
        # 삭제 확인창을 직접 구성하고 버튼 문구도 "삭제" / "취소"로 명확히 표시합니다.
        message_box = QMessageBox(self)
        message_box.setWindowTitle("삭제 확인")
        message_box.setIcon(QMessageBox.Question)
        message_box.setText("정말로 이 기록을 삭제하시겠습니까?")
        message_box.setInformativeText("삭제한 기록은 되돌릴 수 없습니다.")
        delete_button = message_box.addButton("삭제", QMessageBox.AcceptRole)
        cancel_button = message_box.addButton("취소", QMessageBox.RejectRole)
        message_box.setDefaultButton(cancel_button)
        message_box.exec()

        if message_box.clickedButton() != delete_button:
            return

        del self.records[original_index]
        self.refresh_all()
        self.auto_save_after_change()

    def sell_zogak(self, original_index: int) -> None:
        if not (0 <= original_index < len(self.records)):
            return

        record = self.records[original_index]
        if record.category != CATEGORY_ZOGAK:
            return

        price, ok = QInputDialog.getInt(
            self,
            "조각 판매 정산",
            f"{record.amount:,}개의 조각을 판매합니다.\n개당 판매 메소 가격을 입력해 주세요.\n\n5% 수수료가 자동 적용됩니다.",
            value=0,
            minValue=1,
            maxValue=2_000_000_000,
        )
        if not ok:
            return

        total_meso = math.floor(record.amount * price * 0.95)
        self.records[original_index] = LedgerRecord(
            date=record.date,
            type=TYPE_INCOME,
            category=CATEGORY_MESO,
            amount=total_meso,
        )
        self.refresh_all()
        self.auto_save_after_change()

    def processed_records(self) -> list[tuple[int, LedgerRecord]]:
        filter_value = self.filter_combo.currentText()
        sort_value = self.sort_combo.currentText()

        result: list[tuple[int, LedgerRecord]] = list(enumerate(self.records))

        if filter_value == CATEGORY_MESO:
            result = [(idx, record) for idx, record in result if record.category == CATEGORY_MESO]
        elif filter_value == CATEGORY_ZOGAK:
            result = [(idx, record) for idx, record in result if record.category == CATEGORY_ZOGAK]

        if sort_value == "최신순":
            result.sort(key=lambda pair: parse_any_date(pair[1].date), reverse=True)
        elif sort_value == "금액높은순":
            result.sort(key=lambda pair: pair[1].amount, reverse=True)
        elif sort_value == "금액낮은순":
            result.sort(key=lambda pair: pair[1].amount)

        return result

    # --------------------------------------------------
    # 화면 갱신
    # --------------------------------------------------
    def refresh_all(self) -> None:
        self.refresh_file_label()
        self.render_table()
        self.update_totals()
        self.update_graph()

    def refresh_file_label(self) -> None:
        if self.current_file_path:
            self.file_name_label.setText(f"현재 파일: {self.current_file_path.name} / 자동 저장 활성화")
        else:
            self.file_name_label.setText("현재 파일: 없음 / 자동 임시 저장만 사용 중")

    def update_amount_unit_display(self) -> None:
        try:
            value = int(float(self.amount_input.text() or 0))
        except ValueError:
            value = 0
        self.amount_unit_label.setText(format_korean_unit(value, self.category_combo.currentText()))

    def render_table(self) -> None:
        processed = self.processed_records()
        self.table.clearContents()
        self.table.setRowCount(len(processed))

        for row, (original_index, record) in enumerate(processed):
            # 변경: 한 화면에 더 많은 기록이 보이도록 행 높이를 압축하되 버튼이 잘리지 않을 만큼만 확보합니다.
            self.table.setRowHeight(row, 52)

            self.table.setItem(row, 0, create_readonly_item(record.date, Qt.AlignCenter))

            type_item = create_readonly_item(record.type, Qt.AlignCenter)
            type_item.setForeground(QColor("#2563eb") if record.type == TYPE_INCOME else QColor("#dc2626"))
            type_font = type_item.font()
            type_font.setBold(True)
            type_item.setFont(type_font)
            self.table.setItem(row, 1, type_item)

            category_item = create_readonly_item(record.category, Qt.AlignLeft | Qt.AlignVCenter)
            category_item.setIcon(self.meso_icon if record.category == CATEGORY_MESO else self.zogak_icon)
            category_font = category_item.font()
            category_font.setBold(True)
            category_item.setFont(category_font)
            self.table.setItem(row, 2, category_item)

            sign = "+" if record.type == TYPE_INCOME else "-"
            amount_item = create_readonly_item(f"{sign} {record.amount:,}", Qt.AlignRight | Qt.AlignVCenter)
            amount_item.setForeground(QColor("#2563eb") if record.type == TYPE_INCOME else QColor("#dc2626"))
            amount_font = amount_item.font()
            amount_font.setBold(True)
            amount_item.setFont(amount_font)
            self.table.setItem(row, 3, amount_item)

            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(0, 0, 0, 0)
            action_layout.setSpacing(4)
            action_layout.setAlignment(Qt.AlignCenter)

            edit_btn = make_action_button("수정", "ActionEditButton")
            delete_btn = make_action_button("삭제", "ActionDeleteButton")
            edit_btn.clicked.connect(lambda checked=False, idx=original_index: self.edit_record(idx))
            delete_btn.clicked.connect(lambda checked=False, idx=original_index: self.delete_record(idx))

            action_layout.addWidget(edit_btn)
            action_layout.addWidget(delete_btn)

            if record.category == CATEGORY_ZOGAK:
                sell_btn = make_action_button("판매", "ActionSellButton")
                sell_btn.clicked.connect(lambda checked=False, idx=original_index: self.sell_zogak(idx))
                action_layout.addWidget(sell_btn)

            self.table.setCellWidget(row, 4, action_widget)

        self.table.viewport().update()

    def get_price_per_zogak(self) -> int:
        try:
            return int(float(self.price_input.text() or 0))
        except ValueError:
            return 0

    def update_totals(self) -> None:
        total_meso = sum(signed_amount(record) for record in self.records if record.category == CATEGORY_MESO)
        total_zogak = sum(signed_amount(record) for record in self.records if record.category == CATEGORY_ZOGAK)
        price = self.get_price_per_zogak()
        total_profit = total_meso + total_zogak * price

        self.total_label.setText(f"총 보유량: 메소 {total_meso:,} / 조각 {total_zogak:,}")
        self.total_profit_label.setText(f"통합 예상 수익: {total_profit:,} 메소")

    def update_graph(self) -> None:
        days = int(self.period_combo.currentData())
        use_calc = self.use_zogak_calc_checkbox.isChecked()
        price = self.get_price_per_zogak()
        self.chart.update_chart(self.records, days, use_calc, price)


# ==================================================
# 프로그램 실행부
# ==================================================
def main() -> None:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("Local")

    configure_matplotlib_korean_font()

    window = MapleLedgerWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
