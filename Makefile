.PHONY: next where status active take done waiting ui help
# GNU make treats words after the target as additional goals. Mark those
# argument words as no-op goals so `make done T3` invokes only the done recipe.
.PHONY: $(filter-out done,$(MAKECMDGOALS))

PY     ?= python3
SCRIPT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))/plan.py
UI_SCRIPT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))/ui_server.py

help: ## Show commands
	@echo "Usage:"
	@echo "  make next                 # prossimo task (avanza + marca in_progress)"
	@echo "  make where                # dove ero rimasto (legge solo Current)"
	@echo "  make active               # lista tutti i task attivi"
	@echo "  make ui                   # avvia la UI locale (Ctrl+C per fermarla)"
	@echo "  make take T=T1            # prendi un task specifico"
	@echo "  make done T3              # chiudi task e passa al prossimo"
	@echo "  make waiting T=T1 M=...   # segna task in attesa (delegato) e passa al prossimo"

next: ## Next task
	@$(PY) $(SCRIPT) next

where status: ## Current status
	@$(PY) $(SCRIPT) where

active: ## List all active tasks
	@$(PY) $(SCRIPT) active

ui: ## Start the local web UI
	@$(PY) $(UI_SCRIPT)

take: ## Take specific task (T=T1)
	@$(PY) $(SCRIPT) take $(T)

done: ## Close task (e.g. make done T3)
	@$(PY) $(SCRIPT) done $(if $(T),$(T),$(word 2,$(MAKECMDGOALS)))

waiting: ## Mark waiting (T=T1 M="reason")
	@$(PY) $(SCRIPT) waiting $(T) $(M)
