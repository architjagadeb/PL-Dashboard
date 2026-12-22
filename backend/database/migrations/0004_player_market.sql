-- Price and ownership of a player in the current season, as of the last run that wrote the row.
-- price_tenths is in tenths of a million pounds (105 is £10.5m); both are NULL when the provider
-- did not give them. They are display and filter values only: no model reads them.
ALTER TABLE player_season ADD COLUMN price_tenths INTEGER CHECK (price_tenths IS NULL OR price_tenths >= 0);
ALTER TABLE player_season ADD COLUMN selected_by_percent REAL CHECK (selected_by_percent IS NULL OR selected_by_percent BETWEEN 0 AND 100);
