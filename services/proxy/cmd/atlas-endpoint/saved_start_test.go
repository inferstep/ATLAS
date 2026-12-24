package main

import "testing"

func TestTheSavedStartIsOnUnlessItsSettingIsFalse(t *testing.T) {
	t.Setenv("ATLAS_SAVED_START_FOLDER", "/run/atlas-slots")
	for value, want := range map[string]bool{"": true, "true": true, "false": false} {
		t.Setenv("ATLAS_SAVED_START", value)
		handler := productHandler("", "", "", 1, candidates{})

		err := setSavedStart(&handler)

		if err != nil || handler.SavedStart != want || handler.SavedStartFolder != "/run/atlas-slots" {
			t.Errorf("ATLAS_SAVED_START=%q: switch %v, folder %q, error %v", value, handler.SavedStart, handler.SavedStartFolder, err)
		}
	}
}

func TestAWrongSavedStartSettingIsAnError(t *testing.T) {
	t.Setenv("ATLAS_SAVED_START", "sometimes")
	handler := productHandler("", "", "", 1, candidates{})
	if err := setSavedStart(&handler); err == nil {
		t.Error("the setting was accepted")
	}
}
