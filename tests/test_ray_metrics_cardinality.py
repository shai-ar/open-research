import unittest

from experiments.ray_metrics_cardinality import parse_exposition, parse_labels, summarize_snapshot


class PrometheusParserTests(unittest.TestCase):
    def test_histogram_family_counts_all_three_sample_kinds(self):
        report = parse_exposition(
            '# HELP ray_data_latency duration\n'
            '# TYPE ray_data_latency histogram\n'
            'ray_data_latency_bucket{dataset="d1",operator="map",le="1"} 2\n'
            'ray_data_latency_bucket{dataset="d1",operator="map",le="+Inf"} 3\n'
            'ray_data_latency_sum{dataset="d1",operator="map"} 1.5\n'
            'ray_data_latency_count{dataset="d1",operator="map"} 3\n'
        )
        self.assertEqual(report["sample_lines"], 4)
        self.assertEqual(report["unique_series"], 4)
        self.assertEqual(report["families"]["ray_data_latency"]["type"], "histogram")
        self.assertEqual(report["families"]["ray_data_latency"]["samples"], 4)
        self.assertEqual(report["histogram_sample_lines"], 4)
        self.assertEqual(report["dataset_operator_pairs"], 1)

    def test_series_identity_is_name_and_canonical_labels(self):
        report = parse_exposition(
            'requests_total{method="GET",code="200"} 1\n'
            'requests_total{code="200",method="GET"} 2\n'
            'requests_total{method="POST",code="200"} 3\n'
        )
        self.assertEqual(report["sample_lines"], 3)
        self.assertEqual(report["unique_series"], 2)

    def test_escaped_label_values_and_cardinality(self):
        labels = parse_labels(r'dataset="line\\nfeed",operator="map\\"')
        self.assertEqual(labels, (("dataset", "line\nfeed"), ("operator", "map\\")))
        report = parse_exposition(
            'ray_data_rows{dataset="d1",operator="map"} 1\n'
            'ray_data_rows{dataset="d2",operator="map"} 2\n'
        )
        self.assertEqual(report["label_cardinality"], {"dataset": 2, "operator": 1})

    def test_duplicate_label_names_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate label"):
            parse_labels('a="1",a="2"')

    def test_malformed_label_syntax_rejected(self):
        with self.assertRaisesRegex(ValueError, "invalid label"):
            parse_labels('a="1",broken')

    def test_malformed_sample_rejected_with_line_number(self):
        with self.assertRaisesRegex(ValueError, "line 2"):
            parse_exposition('# TYPE requests_total counter\nnot a sample')

    def test_values_are_not_retained_and_snapshot_is_hashed(self):
        payload = b'build_info{version="1"} 1\n'
        report = summarize_snapshot("fixture.prom", payload)
        self.assertEqual(report["bytes"], len(payload))
        self.assertEqual(len(report["sha256"]), 64)
        self.assertNotIn("value", report)


if __name__ == "__main__":
    unittest.main()
