// Local contract exercise. Use the shipped synthetic inputs only.
// httptest invokes a handler in memory without listening on a network port.
package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
)

type Example struct {
	Args []struct {
		Name     string
		Language string
	}
}

type Response struct {
	Status int               `json:"status"`
	Type   string            `json:"content_type"`
	Body   map[string]string `json:"body"`
}

// These alternative rules keep all three example revisions directly inspectable.
var spanish = map[string]func(string) bool{
	"baseline":   func(language string) bool { return false },
	"regression": func(language string) bool { return language != "" },
	"candidate":  func(language string) bool { return language == "es" },
}

func welcome(localized func(string) bool) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet || r.URL.Path != "/welcome" {
			http.NotFound(w, r)
			return
		}
		name := r.URL.Query().Get("name")
		message := fmt.Sprintf("Hello, %s!", name)
		if localized(r.URL.Query().Get("language")) {
			message = fmt.Sprintf("¡Hola, %s!", name)
		}
		w.Header().Set("Content-Type", "application/json")
		if err := json.NewEncoder(w).Encode(map[string]string{"message": message}); err != nil {
			panic(err)
		}
	}
}

func main() {
	var contract struct{ Cases []Example }
	// The Go program uses only inputs. It never reads the expected answers or entrypoint label.
	if err := json.NewDecoder(os.Stdin).Decode(&contract); err != nil || len(contract.Cases) != 3 {
		panic("use the three welcome examples")
	}
	reports := make(map[string][]Response)
	for version, localized := range spanish {
		handler := welcome(localized)
		for _, example := range contract.Cases {
			if len(example.Args) != 1 || example.Args[0].Name == "" {
				panic("a case requires one named visitor")
			}
			user := example.Args[0]
			query := url.Values{"name": {user.Name}}
			if user.Language != "" {
				query.Set("language", user.Language)
			}
			recorder := httptest.NewRecorder()
			handler.ServeHTTP(recorder, httptest.NewRequest(http.MethodGet, "/welcome?"+query.Encode(), nil))
			row := Response{Status: recorder.Code, Type: recorder.Header().Get("Content-Type")}
			if err := json.NewDecoder(recorder.Body).Decode(&row.Body); err != nil {
				panic(err)
			}
			reports[version] = append(reports[version], row)
		}
	}
	out := json.NewEncoder(os.Stdout)
	out.SetIndent("", "  ")
	if err := out.Encode(reports); err != nil {
		panic(err)
	}
}
