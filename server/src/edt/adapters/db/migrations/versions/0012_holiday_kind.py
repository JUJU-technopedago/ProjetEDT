"""Jours travaillés exceptionnels : sorte des dates chargées et des corrections

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-10

Colonne ``kind`` (``holiday`` ou ``workday``) ajoutée à ``holiday`` et ``holiday_override`` ;
les lignes existantes sont des jours fériés (valeur par défaut). Un jour travaillé
exceptionnel peut n'avoir aucun nom : les contraintes de nom l'exemptent.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# La migration 0008 a créé ses contraintes CHECK sous un nom préfixé deux fois par la
# convention de nommage (« ck_holiday_ck_holiday_name_not_empty ») : c'est ce nom, tel quel
# (``op.f``), qu'il faut retirer.


def _kind_column() -> sa.Column[str]:
    return sa.Column("kind", sa.Text(), server_default="holiday", nullable=False)


def upgrade() -> None:
    with op.batch_alter_table("holiday") as batch:
        batch.add_column(_kind_column())
        batch.drop_constraint(op.f("ck_holiday_ck_holiday_name_not_empty"), type_="check")
        batch.create_check_constraint(
            op.f("ck_holiday_name_not_empty"), "kind = 'workday' OR length(trim(name)) > 0"
        )
        batch.create_check_constraint(
            op.f("ck_holiday_kind_known"), "kind IN ('holiday', 'workday')"
        )
    with op.batch_alter_table("holiday_override") as batch:
        batch.add_column(_kind_column())
        batch.drop_constraint(
            op.f("ck_holiday_override_ck_holiday_override_name_required"), type_="check"
        )
        batch.create_check_constraint(
            op.f("ck_holiday_override_name_required"),
            "kind = 'workday' OR action NOT IN ('add', 'correct') OR length(trim(name)) > 0",
        )
        batch.create_check_constraint(
            op.f("ck_holiday_override_kind_known"), "kind IN ('holiday', 'workday')"
        )


def downgrade() -> None:
    # Les migrations ne reviennent jamais en arrière : restaurer une sauvegarde.
    raise NotImplementedError
