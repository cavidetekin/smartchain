"""Liste tanımları (K-87). Her liste /api/<ad>/columns, /query, /values uç noktalarını alır."""
from .audit_log import AUDIT_LOG
from .data_entities import DATA_ENTITIES, INTEGRATION_ENTITIES
from .data_quality import DATA_QUALITY_DEMAND_CHAIN, DATA_QUALITY_IGNORED, DATA_QUALITY_WARNINGS
from .data_rules import DATA_RULES
from .definition import ListDefinition
from .field_definitions import FIELD_DEFINITIONS
from .flow_runs import FLOW_RUNS
from .flows import FLOWS
from .history import RECORD_HISTORY, RECORD_HISTORY_MANY
from .import_findings import IMPORT_FINDINGS
from .jobs import JOB_QUEUE, JOB_RUNS, SYSTEM_EVENTS
from .master_data import MASTER_LISTS, TRANSACTION_LISTS
from .materials import MATERIALS
from .period_tables import PERIOD_TABLES
from .plan_tables import PLAN_TABLES
from .plan_demand import PLAN_DEMAND_LISTS
from .plan_material import PLAN_MATERIAL_LISTS
from .capacity import CAPACITY_LISTS
from .model_constraints import MODEL_CONSTRAINT_LISTS
from .supplier_limits import SUPPLIER_LIMIT_LISTS
from .material_holds import MATERIAL_HOLD_LISTS
from .priorities import PRIORITY_LISTS, TRANSACTION_WITH_PRIORITY
from .scenarios import SCENARIOS
from .raw_compare import RAW_COMPARE, RAW_COMPARE_CHANGES, RAW_COMPARE_ROWS
from .transfer_history import TRANSFER_HISTORY
from .users import USERS
from .validation import RECORDS_LISTS, VALIDATION_RULES

LISTS: tuple[ListDefinition, ...] = (INTEGRATION_ENTITIES, MATERIALS, USERS, FIELD_DEFINITIONS, JOB_QUEUE, JOB_RUNS, SYSTEM_EVENTS, AUDIT_LOG, DATA_ENTITIES, IMPORT_FINDINGS,
                                VALIDATION_RULES, DATA_RULES, TRANSFER_HISTORY, *RECORDS_LISTS, RAW_COMPARE, RAW_COMPARE_CHANGES, *RAW_COMPARE_ROWS, FLOWS, FLOW_RUNS,
                                *MASTER_LISTS, *TRANSACTION_LISTS, RECORD_HISTORY, RECORD_HISTORY_MANY,
                                DATA_QUALITY_WARNINGS, DATA_QUALITY_IGNORED, DATA_QUALITY_DEMAND_CHAIN, SCENARIOS, *PERIOD_TABLES, *CAPACITY_LISTS, *MODEL_CONSTRAINT_LISTS, *SUPPLIER_LIMIT_LISTS,
                                *MATERIAL_HOLD_LISTS, *PRIORITY_LISTS, *PLAN_TABLES, *PLAN_MATERIAL_LISTS, *PLAN_DEMAND_LISTS)
# İşlem verisi'nin Satış siparişi ve Tahmin listeleri hesaplanan öncelik alanlarını taşır (K-195): aynı ad, senaryoya göre kurulan kaynak
LISTS = tuple(TRANSACTION_WITH_PRIORITY.get(d.name, d) for d in LISTS)
