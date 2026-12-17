# Entrance key labels

Room setup groups all three existing entrance keys together. Each has an editable label and key value. The third key retains its existing card_code storage and validation field; card_code_label is added alongside password_one_label and password_two_label. Its default preserves the existing Time-travel access card label for saved configurations that do not yet specify it.

GET/PUT /api/operator/config stores the third label with the other setup values. GET /api/game/config returns all three labels and the duration, without key values. Existing callers may omit card_code_label. All three labels require visible text and support up to 60 characters. Unlock request fields and matching behavior remain unchanged.
