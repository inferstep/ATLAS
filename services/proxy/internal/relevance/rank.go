package relevance

import (
	"cmp"
	"maps"
	"math"
	"regexp"
	"slices"
	"strings"
)

// The constants of the BM25 score.
const (
	k1 = 1.2
	b  = 0.75
)

var (
	word = regexp.MustCompile(`[A-Za-z_][A-Za-z0-9_]*|\p{Nd}+`)
	// upperBeforeWord finds the border in HTTPServer: a run of upper case letters and then a word with a capital.
	upperBeforeWord = regexp.MustCompile(`([A-Z]+)([A-Z][a-z])`)
	wordPart        = regexp.MustCompile(`[A-Z]?[a-z]+|[A-Z]+|\p{Nd}+`)
)

// words gives each word of the text in lower case, and also its parts: getUserName gives getusername, get, user and name.
func words(text string) []string {
	var found []string
	for _, whole := range word.FindAllString(text, -1) {
		found = append(found, strings.ToLower(whole))
		parts := wordPart.FindAllString(upperBeforeWord.ReplaceAllString(whole, "${1}_${2}"), -1)
		if len(parts) > 1 {
			for _, part := range parts {
				found = append(found, strings.ToLower(part))
			}
		}
	}
	return found
}

// Rank gives the indexes of the regions that have a word of the query, the best BM25 score first.
// For equal scores the newer region comes first.
func Rank(regions []Region, query string) []int {
	counts := make([]map[string]int, len(regions)) // How many times each word is in each region.
	lengths := make([]int, len(regions))
	regionsWith := map[string]int{} // How many regions have each word.
	var total int
	for i, region := range regions {
		counts[i] = map[string]int{}
		for _, w := range words(region.Text) {
			counts[i][w]++
			lengths[i]++
		}
		for w := range counts[i] {
			regionsWith[w]++
		}
		total += lengths[i]
	}
	meanLength := float64(total) / float64(len(regions))

	// The words have a fixed order, because the order of an addition can change the last bit of a score.
	queryWords := slices.Compact(slices.Sorted(slices.Values(words(query))))
	scores := map[int]float64{}
	for i := range regions {
		for _, w := range queryWords {
			if counts[i][w] == 0 {
				continue
			}
			times, with := float64(counts[i][w]), float64(regionsWith[w])
			rarity := math.Log(1 + (float64(len(regions))-with+0.5)/(with+0.5))
			scores[i] += rarity * times * (k1 + 1) / (times + k1*(1-b+b*float64(lengths[i])/meanLength))
		}
	}
	return slices.SortedFunc(maps.Keys(scores), func(i, j int) int {
		return cmp.Or(cmp.Compare(scores[j], scores[i]), cmp.Compare(j, i))
	})
}
