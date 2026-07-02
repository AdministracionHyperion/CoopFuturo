"""Main GUI window — PyQt6 with professional dark theme.

Tabs: Campaign | Scheduler ML | DDIs | Analytics | Settings
"""

from __future__ import annotations

from typing import Any, Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPalette
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QStatusBar,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QToolBar,
    QVBoxLayout,
    QWidget,
)


class MainWindow(QMainWindow):
    def __init__(self, app_controller: Any = None):
        super().__init__()
        self._ctrl = app_controller
        self._setup_dark_theme()
        self._build_ui()
        self._setup_realtime_updates()

    def _setup_dark_theme(self) -> None:
        palette = QPalette()
        palette.setColor(QPalette.ColorRole.Window, QColor(18, 18, 18))
        palette.setColor(QPalette.ColorRole.WindowText, QColor(220, 220, 220))
        palette.setColor(QPalette.ColorRole.Base, QColor(30, 30, 30))
        palette.setColor(QPalette.ColorRole.AlternateBase, QColor(38, 38, 38))
        palette.setColor(QPalette.ColorRole.Button, QColor(45, 45, 45))
        palette.setColor(QPalette.ColorRole.ButtonText, QColor(220, 220, 220))
        palette.setColor(QPalette.ColorRole.Highlight, QColor(0, 120, 212))
        self.setPalette(palette)

        self.setStyleSheet("""
            QMainWindow { background: #121212; }
            QTabWidget::pane { border: 1px solid #333; background: #1a1a1a; }
            QTabBar::tab {
                background: #252525; color: #aaa;
                padding: 10px 24px; border-radius: 4px 4px 0 0;
            }
            QTabBar::tab:selected { background: #1a1a1a; color: #fff; }
            QPushButton {
                background: #0078d4; color: white; border: none;
                padding: 8px 18px; border-radius: 6px; font-weight: bold;
            }
            QPushButton:hover { background: #1090e8; }
            QPushButton:disabled { background: #333; color: #666; }
            QPushButton#stop { background: #c42b2b; }
            QPushButton#stop:hover { background: #e03333; }
            QPushButton#pause { background: #7b5ea7; }
            QGroupBox {
                border: 1px solid #333; border-radius: 8px;
                margin-top: 8px; padding: 12px;
                color: #ccc; font-weight: bold;
            }
            QLabel#metric {
                font-size: 28px; font-weight: bold; color: #0078d4;
            }
            QProgressBar {
                background: #2a2a2a; border: 1px solid #444;
                border-radius: 4px; height: 16px;
            }
            QProgressBar::chunk { background: #0078d4; border-radius: 3px; }
            QTableWidget {
                background: #1a1a1a; gridline-color: #2a2a2a;
                color: #ddd; border: none;
            }
            QTableWidget::item:selected { background: #0078d4; }
            QHeaderView::section {
                background: #252525; color: #aaa;
                padding: 8px; border: none;
            }
            QComboBox {
                background: #252525; color: #ddd;
                border: 1px solid #444; padding: 6px 10px; border-radius: 4px;
            }
            QSpinBox {
                background: #252525; color: #ddd;
                border: 1px solid #444; padding: 6px; border-radius: 4px;
            }
        """)

    def _build_ui(self) -> None:
        self.setWindowTitle("Dialer AI — Sistema de Llamadas Avanzado")
        self.setMinimumSize(1400, 900)

        toolbar = QToolBar()
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(12, 8, 12, 8)

        self._status_bar = QStatusBar()
        self.setStatusBar(self._status_bar)

        tabs = QTabWidget()
        tabs.addTab(self._build_campaign_tab(), "Campana")
        tabs.addTab(self._build_scheduler_tab(), "Scheduler ML")
        tabs.addTab(self._build_ddi_tab(), "DDIs / Numeros")
        tabs.addTab(self._build_analytics_tab(), "Analytics")
        tabs.addTab(self._build_settings_tab(), "Configuracion")
        layout.addWidget(tabs)

    def _build_campaign_tab(self) -> QWidget:
        w = QWidget()
        main_layout = QHBoxLayout(w)

        left = QWidget()
        left.setMaximumWidth(380)
        left_layout = QVBoxLayout(left)

        agent_group = QGroupBox("Agente ElevenLabs")
        agent_layout = QVBoxLayout(agent_group)
        self._agent_combo = QComboBox()
        self._agent_combo.setPlaceholderText("Cargando agentes...")
        refresh_agents_btn = QPushButton("Actualizar")
        refresh_agents_btn.clicked.connect(self._load_agents)
        agent_layout.addWidget(self._agent_combo)
        agent_layout.addWidget(refresh_agents_btn)
        left_layout.addWidget(agent_group)

        contacts_group = QGroupBox("Lista de Contactos")
        contacts_layout = QVBoxLayout(contacts_group)
        self._load_excel_btn = QPushButton("Cargar Excel / CSV")
        self._load_excel_btn.clicked.connect(self._load_contacts_file)
        self._contacts_count_label = QLabel("0 contactos cargados")
        self._contacts_count_label.setStyleSheet("color: #0078d4; font-weight: bold;")
        contacts_layout.addWidget(self._load_excel_btn)
        contacts_layout.addWidget(self._contacts_count_label)
        self._load_from_db_btn = QPushButton("Cargar desde Base de Datos")
        self._load_from_db_btn.clicked.connect(self._load_from_db)
        contacts_layout.addWidget(self._load_from_db_btn)
        left_layout.addWidget(contacts_group)

        cps_group = QGroupBox("Velocidad (CPS)")
        cps_layout = QVBoxLayout(cps_group)
        self._auto_ml_check = QCheckBox("Auto ML Scheduler")
        self._auto_ml_check.setChecked(True)
        self._cps_spin = QSpinBox()
        self._cps_spin.setRange(1, 100)
        self._cps_spin.setValue(35)
        self._cps_spin.setEnabled(False)
        self._auto_ml_check.toggled.connect(
            lambda checked: self._cps_spin.setEnabled(not checked)
        )
        cps_layout.addWidget(self._auto_ml_check)
        cps_layout.addWidget(QLabel("CPS Manual:"))
        cps_layout.addWidget(self._cps_spin)
        left_layout.addWidget(cps_group)

        controls = QHBoxLayout()
        self._start_btn = QPushButton("INICIAR")
        self._start_btn.clicked.connect(self._start_campaign)
        self._pause_btn = QPushButton("PAUSAR")
        self._pause_btn.setObjectName("pause")
        self._pause_btn.setEnabled(False)
        self._pause_btn.clicked.connect(self._pause_campaign)
        self._stop_btn = QPushButton("DETENER")
        self._stop_btn.setObjectName("stop")
        self._stop_btn.setEnabled(False)
        self._stop_btn.clicked.connect(self._stop_campaign)
        controls.addWidget(self._start_btn)
        controls.addWidget(self._pause_btn)
        controls.addWidget(self._stop_btn)
        left_layout.addLayout(controls)
        left_layout.addStretch()

        right = QWidget()
        right_layout = QVBoxLayout(right)

        kpis = QWidget()
        kpi_layout = QHBoxLayout(kpis)
        self._kpi_launched = self._make_kpi_widget("Lanzadas", "0")
        self._kpi_answered = self._make_kpi_widget("Contestadas", "0")
        self._kpi_contact_rate = self._make_kpi_widget("Contact Rate", "0.0%")
        self._kpi_cps = self._make_kpi_widget("CPS Actual", "0")
        kpi_layout.addWidget(self._kpi_launched)
        kpi_layout.addWidget(self._kpi_answered)
        kpi_layout.addWidget(self._kpi_contact_rate)
        kpi_layout.addWidget(self._kpi_cps)
        right_layout.addWidget(kpis)

        self._progress = QProgressBar()
        right_layout.addWidget(self._progress)

        self._calls_table = QTableWidget()
        self._calls_table.setColumnCount(6)
        self._calls_table.setHorizontalHeaderLabels(
            ["Hora", "Numero", "DDI", "Estado", "Duracion", "Conversation ID"]
        )
        self._calls_table.horizontalHeader().setStretchLastSection(True)
        right_layout.addWidget(self._calls_table)

        main_layout.addWidget(left)
        main_layout.addWidget(right, stretch=1)
        return w

    def _build_scheduler_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)

        info = QLabel("ML Scheduler ajusta CPS por hora del dia basado en datos historicos")
        info.setStyleSheet("color: #0078d4; padding: 8px; font-size: 14px;")
        layout.addWidget(info)

        self._schedule_table = QTableWidget()
        self._schedule_table.setColumnCount(4)
        self._schedule_table.setHorizontalHeaderLabels(
            ["Hora", "CPS Base", "CPS ML", "Contact Rate"]
        )
        self._schedule_table.setRowCount(12)
        from infrastructure.ml.scheduler_model import COLOMBIA_CPS_SCHEDULE
        for i, hour in enumerate(range(7, 19)):
            self._schedule_table.setItem(i, 0, QTableWidgetItem(f"{hour:02d}:00"))
            cps_val = COLOMBIA_CPS_SCHEDULE.get((hour, 2), 20)
            self._schedule_table.setItem(i, 1, QTableWidgetItem(str(cps_val)))
            self._schedule_table.setItem(i, 2, QTableWidgetItem("--"))
            self._schedule_table.setItem(i, 3, QTableWidgetItem("--"))

        layout.addWidget(self._schedule_table)

        retrain_btn = QPushButton("Forzar Reentrenamiento ML")
        retrain_btn.clicked.connect(self._force_retrain)
        layout.addWidget(retrain_btn)

        return w

    def _build_ddi_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)

        ddi_toolbar = QHBoxLayout()
        self._add_ddi_btn = QPushButton("Agregar Numero SIP")
        self._add_ddi_btn.clicked.connect(self._show_add_ddi_dialog)
        self._sync_11labs_btn = QPushButton("Sincronizar desde ElevenLabs")
        self._sync_11labs_btn.clicked.connect(self._sync_ddi_from_11labs)
        ddi_toolbar.addWidget(self._add_ddi_btn)
        ddi_toolbar.addWidget(self._sync_11labs_btn)

        from infrastructure.ddi_calculator import calculate_required_ddis
        calc = calculate_required_ddis(1_000_000)
        self._ddi_calc_label = QLabel(calc["message"])
        self._ddi_calc_label.setStyleSheet("color: #0078d4; padding: 8px;")

        self._ddi_table = QTableWidget()
        self._ddi_table.setColumnCount(7)
        self._ddi_table.setHorizontalHeaderLabels(
            ["Numero", "Label", "Provider", "Agente", "Calls Hoy", "Total Calls", "Estado"]
        )
        self._ddi_table.horizontalHeader().setStretchLastSection(True)

        layout.addLayout(ddi_toolbar)
        layout.addWidget(self._ddi_calc_label)
        layout.addWidget(self._ddi_table)
        return w

    def _build_analytics_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)

        self._analytics_table = QTableWidget()
        self._analytics_table.setColumnCount(8)
        self._analytics_table.setHorizontalHeaderLabels(
            ["Campana", "Estado", "Total", "Contestadas", "Voicemail",
             "Fallidas", "Contact Rate", "Duracion Prom"]
        )
        self._analytics_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self._analytics_table)

        refresh_btn = QPushButton("Actualizar Analytics")
        refresh_btn.clicked.connect(self._refresh_analytics)
        layout.addWidget(refresh_btn)

        return w

    def _build_settings_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)

        db_group = QGroupBox("Base de Datos")
        db_layout = QVBoxLayout(db_group)
        self._db_status_label = QLabel("Desconectado")
        self._db_status_label.setStyleSheet("color: #c42b2b;")
        db_connect_btn = QPushButton("Probar Conexion")
        db_connect_btn.clicked.connect(self._test_db_connection)
        db_layout.addWidget(self._db_status_label)
        db_layout.addWidget(db_connect_btn)
        layout.addWidget(db_group)

        engine_group = QGroupBox("Motor de Llamadas")
        engine_layout = QVBoxLayout(engine_group)
        self._max_concurrent_spin = QSpinBox()
        self._max_concurrent_spin.setRange(10, 2000)
        self._max_concurrent_spin.setValue(500)
        engine_layout.addWidget(QLabel("Max Concurrent Calls:"))
        engine_layout.addWidget(self._max_concurrent_spin)
        self._target_daily_spin = QSpinBox()
        self._target_daily_spin.setRange(1000, 10_000_000)
        self._target_daily_spin.setValue(1_000_000)
        self._target_daily_spin.setSingleStep(100_000)
        engine_layout.addWidget(QLabel("Target Daily Calls:"))
        engine_layout.addWidget(self._target_daily_spin)
        layout.addWidget(engine_group)

        layout.addStretch()
        return w

    def _make_kpi_widget(self, label: str, value: str) -> QGroupBox:
        group = QGroupBox(label)
        layout = QVBoxLayout(group)
        value_label = QLabel(value)
        value_label.setObjectName("metric")
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(value_label)
        group.value_label = value_label  # type: ignore[attr-defined]
        return group

    def _setup_realtime_updates(self) -> None:
        self._update_timer = QTimer()
        self._update_timer.timeout.connect(self._update_metrics)
        self._update_timer.start(1000)

    def _update_metrics(self) -> None:
        if self._ctrl and hasattr(self._ctrl, "is_running") and self._ctrl.is_running:
            stats = self._ctrl.get_stats()
            self._kpi_launched.value_label.setText(f"{stats.launched:,}")  # type: ignore
            self._kpi_answered.value_label.setText(f"{stats.answered:,}")  # type: ignore
            self._kpi_contact_rate.value_label.setText(f"{stats.contact_rate:.1%}")  # type: ignore
            self._kpi_cps.value_label.setText(f"{stats.current_cps}")  # type: ignore
            total = stats.total_contacts or 1
            self._progress.setValue(int(stats.launched / total * 100))

    def _load_agents(self) -> None:
        if self._ctrl:
            self._ctrl.load_agents(self._agent_combo)

    def _load_contacts_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar archivo de contactos", "",
            "Archivos (*.xlsx *.xls *.csv);;Todos (*)"
        )
        if path and self._ctrl:
            count = self._ctrl.load_contacts_file(path)
            self._contacts_count_label.setText(f"{count:,} contactos cargados")

    def _load_from_db(self) -> None:
        if self._ctrl:
            self._ctrl.load_from_db()

    def _start_campaign(self) -> None:
        self._start_btn.setEnabled(False)
        self._pause_btn.setEnabled(True)
        self._stop_btn.setEnabled(True)
        if self._ctrl:
            agent_id = self._agent_combo.currentData() or self._agent_combo.currentText()
            use_ml = self._auto_ml_check.isChecked()
            manual_cps = self._cps_spin.value() if not use_ml else None
            self._ctrl.start_campaign(agent_id, use_ml, manual_cps)

    def _pause_campaign(self) -> None:
        if self._ctrl:
            self._ctrl.pause_campaign()
        self._start_btn.setEnabled(True)
        self._pause_btn.setEnabled(False)

    def _stop_campaign(self) -> None:
        if self._ctrl:
            self._ctrl.stop_campaign()
        self._start_btn.setEnabled(True)
        self._pause_btn.setEnabled(False)
        self._stop_btn.setEnabled(False)

    def _show_add_ddi_dialog(self) -> None:
        if self._ctrl:
            self._ctrl.show_add_ddi_dialog(self)

    def _sync_ddi_from_11labs(self) -> None:
        if self._ctrl:
            self._ctrl.sync_ddis(self._ddi_table)

    def _force_retrain(self) -> None:
        if self._ctrl:
            self._ctrl.force_retrain()

    def _refresh_analytics(self) -> None:
        if self._ctrl:
            self._ctrl.refresh_analytics(self._analytics_table)

    def _test_db_connection(self) -> None:
        if self._ctrl:
            ok = self._ctrl.test_db_connection()
            if ok:
                self._db_status_label.setText("Conectado")
                self._db_status_label.setStyleSheet("color: #00c853;")
            else:
                self._db_status_label.setText("Error de conexion")
                self._db_status_label.setStyleSheet("color: #c42b2b;")
