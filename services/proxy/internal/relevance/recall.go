package relevance

import (
	"regexp"
	"slices"
	"strings"

	"github.com/itigges22/atlas-proxy/internal/ledger"
)

const identifierLength = 6 // A shorter name, such as is_ok, is in too many texts.

var (
	identifier = regexp.MustCompile(`[A-Za-z_][A-Za-z0-9_]*`)
	camelCase  = regexp.MustCompile(`[a-z][A-Z]`)
)

// Names gives each file name and each long identifier in snake_case or camelCase of a text one time.
func Names(text string) []string {
	var names []string
	for _, file := range ledger.NamedFiles(text) {
		name := strings.TrimLeft(file, "./~@+-") // The name starts with a word character, as HasName needs.
		if !slices.Contains(names, name) {
			names = append(names, name)
		}
	}
	for _, name := range identifier.FindAllString(text, -1) {
		snakeCase := strings.Contains(strings.Trim(name, "_"), "_")
		if len(name) >= identifierLength && (snakeCase || camelCase.MatchString(name)) && !slices.Contains(names, name) {
			names = append(names, name)
		}
	}
	return names
}

// HasName tells if a text has the name as a complete word: get_user is not in get_user_name.
func HasName(text, name string) bool {
	return strings.Contains(text, name) && regexp.MustCompile(`\b`+regexp.QuoteMeta(name)+`\b`).MatchString(text)
}

// Missing is what the session speaks of, what the request does not show, and what an old region has.
type Missing struct {
	Names []string // Names of the newest model output.
	Files []string // Files that a request without a name can mean.
}

// MissingNames gives the names of the model output that are not in the known text, and that one of the regions has.
func MissingNames(output, known string, regions []Region) []string {
	return slices.DeleteFunc(Names(output), func(name string) bool {
		return HasName(known, name) || !slices.ContainsFunc(regions, func(region Region) bool { return HasName(region.Text, name) })
	})
}

// MissingFiles gives the files that no shown call names, and that the call of one of the regions names.
func MissingFiles(files []string, shown []Call, regions []Region) []string {
	return slices.DeleteFunc(slices.Clone(files), func(file string) bool {
		return slices.ContainsFunc(shown, func(call Call) bool { return call.namesFile(file) }) ||
			!slices.ContainsFunc(regions, func(region Region) bool { return region.Call.namesFile(file) })
	})
}

// Recall gives the index of the best region for each missing name and file, and each region one time.
func Recall(regions []Region, query string, missing Missing) []int {
	if len(missing.Names)+len(missing.Files) == 0 {
		return nil
	}
	order := Rank(regions, strings.Join(slices.Concat([]string{query}, missing.Names, missing.Files), "\n"))
	var recalled []int
	addBest := func(fits func(Region) bool) {
		best := slices.IndexFunc(order, func(i int) bool { return fits(regions[i]) })
		if best >= 0 && !slices.Contains(recalled, order[best]) {
			recalled = append(recalled, order[best])
		}
	}
	for _, name := range missing.Names {
		addBest(func(region Region) bool { return HasName(region.Text, name) })
	}
	for _, file := range missing.Files {
		addBest(func(region Region) bool { return region.Call.namesFile(file) })
	}
	return recalled
}
