# GNU make treats task IDs after take/done/waiting as additional goals. Make
# those argument words no-op goals so the task command handles the ID.
.PHONY: next where status active take done waiting ui help
TASK_ARGS := $(filter-out next where status active take done waiting ui help,$(MAKECMDGOALS))
.PHONY: $(TASK_ARGS)
ifneq ($(TASK_ARGS),)
$(TASK_ARGS):
	@:
endif

PY     ?= python3
SCRIPT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))/plan.py
UI_SCRIPT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))/ui_server.py

help: ## Show commands
	@echo "Usage:"
	@echo "  make next                 # prossimo task (avanza + marca in_progress)"
	@echo "  make where                # dove ero rimasto (legge solo Current)"
	@echo "  make active               # lista tutti i task attivi"
	@echo "  make ui                   # avvia la UI locale (Ctrl+C per fermarla)"
	@echo "  make take T1              # prendi un task specifico"
	@echo "  make done T3              # chiudi task e passa al prossimo"
	@echo "  make waiting T1           # segna task in attesa (delegato) e passa al prossimo"

next: ## Next task
	@$(PY) $(SCRIPT) next

where status: ## Current status
	@$(PY) $(SCRIPT) where

active: ## List all active tasks
	@$(PY) $(SCRIPT) active

ui: ## Start the local web UI
	@$(PY) $(UI_SCRIPT)

take: ## Take specific task (ID)
	@$(PY) $(SCRIPT) take $(if $(T),$(T),$(word 2,$(MAKECMDGOALS)))

done: ## Close task (e.g. make done T3)
	@$(PY) $(SCRIPT) done $(if $(T),$(T),$(word 2,$(MAKECMDGOALS)))

waiting: ## Mark waiting (ID)
	@$(PY) $(SCRIPT) waiting $(if $(T),$(T),$(word 2,$(MAKECMDGOALS)))
