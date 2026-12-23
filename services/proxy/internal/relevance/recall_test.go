package relevance

import (
	"slices"
	"testing"
)

func TestNames(t *testing.T) {
	for _, tc := range []struct {
		text string
		want []string
	}{
		{"I change cart_total and cartTotal in shop/cart.py.", []string{"shop/cart.py", "cart_total", "cartTotal"}},
		{"cat /work/app.go ./tool.sh ~/notes.md", []string{"work/app.go", "tool.sh", "notes.md"}},
		{"cart_total, then cart_total", []string{"cart_total"}},
		{"../cart.py and cart.py", []string{"cart.py"}},
		{"def is_ok(): return HTTP and total and __init__", nil}, // Too short, one part, and one part between underscores.
		{"response.json() from https://example.com/a.json", nil}, // A call and a web address.
	} {
		if got := Names(tc.text); !slices.Equal(got, tc.want) {
			t.Errorf("%q has the names %q, want %q", tc.text, got, tc.want)
		}
	}
}

func TestHasNameWantsACompleteWord(t *testing.T) {
	for _, tc := range []struct {
		text, name string
		want       bool
	}{
		{"call get_user(1)", "get_user", true},
		{"call get_user_name(1)", "get_user", false},
		{"open /work/shop/cart.py", "shop/cart.py", true},
		{"open cart.pyi", "cart.py", false},
		{"open cartXpy", "cart.py", false},
	} {
		if got := HasName(tc.text, tc.name); got != tc.want {
			t.Errorf("%q has the name %q: %t, want %t", tc.text, tc.name, got, tc.want)
		}
	}
}

func TestRecallGivesTheBestRegionOfEachMissingName(t *testing.T) {
	regions := []Region{
		{Text: "cart_total and many other words of a long old result"},
		{Text: "cart_total old_rate"},
		{Text: "cart_totals"}, // Another name.
		{Text: "new_rate"},
	}

	missing := MissingNames("cart_total old_rate new_rate no_region", "the packet has new_rate", regions)
	recalled := Recall(regions, "", Missing{Names: missing})

	if want := []string{"cart_total", "old_rate"}; !slices.Equal(missing, want) {
		t.Errorf("the missing names are %q, want %q", missing, want)
	}
	if want := []int{1}; !slices.Equal(recalled, want) {
		t.Errorf("the recalled regions are %v, want %v: one region has both names", recalled, want)
	}
}

func TestRecallGivesARegionOfEachMissingFile(t *testing.T) {
	regions := []Region{
		{Text: "shell\npytest shop/total.py"}, // This call names no file, and its text is not the text of the file.
		{Text: "edit shop/total.py\nreturn price * count", Call: Call{Path: "shop/total.py"}},
		{Text: "edit shop/cart.py", Call: Call{Path: "shop/cart.py"}},
	}
	files := []string{"shop/total.py", "shop/cart.py", "shop/new.py"}

	missing := MissingFiles(files, []Call{{Path: "shop/cart.py"}}, regions)
	recalled := Recall(regions, "", Missing{Files: missing})

	if want := []string{"shop/total.py"}; !slices.Equal(missing, want) {
		t.Errorf("the missing files are %q, want %q", missing, want)
	}
	if want := []int{1}; !slices.Equal(recalled, want) {
		t.Errorf("the recalled regions are %v, want %v", recalled, want)
	}
}
