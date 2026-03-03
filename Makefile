.DEFAULT_GOAL := help

.PHONY: help task_new lint-sh

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*##' $(MAKEFILE_LIST) | \
		awk -F ':.*## ' '{printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

lint-sh: ## Lint all shell scripts  (shellcheck + shfmt + shellharden)
	@echo "shellcheck..."
	@find tasks -name '*.sh' -exec shellcheck {} +
	@echo "shfmt..."
	@find tasks -name '*.sh' -exec shfmt -d -i 4 {} +
	@echo "shellharden..."
	@find tasks -name '*.sh' -exec shellharden --check {} +
	@echo "All checks passed."

TEMPLATE_DIR := .templates/task

task_new: ## Create a new task  |  name="My Task Name"
ifndef name
	$(error name is required. Usage: make task_new name="My Task Name")
endif
	$(eval SLUG := $(shell echo "$(name)" | tr '[:upper:]' '[:lower:]' | sed 's/[^a-z0-9]/-/g' | sed 's/--*/-/g' | sed 's/^-//;s/-$$//'))
	$(eval DIR := $(shell date +%Y%m%d)-$(SLUG))
	@mkdir -p tasks/$(DIR) build/$(DIR) scratch/$(DIR)
	@sed 's/{{NAME}}/$(name)/g' $(TEMPLATE_DIR)/process.md > tasks/$(DIR)/process.md
	@sed 's/{{NAME}}/$(name)/g' $(TEMPLATE_DIR)/task.md > tasks/$(DIR)/task.md
	@echo "Created:"
	@echo "  tasks/$(DIR)/"
	@echo "  build/$(DIR)/"
	@echo "  scratch/$(DIR)/"
