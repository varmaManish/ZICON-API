# Workspace tables live in each user's own schema, so they are not browsable through the shared
# Django admin. Inspect one user's data with:  SET search_path TO "tenant_<uuid hex>", public;
