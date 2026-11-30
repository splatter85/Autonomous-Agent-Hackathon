# Receiving report

Worker notes.

## Differences for PO-P3-JUDGE-SAMPLE-EMAIL

Shipments compared: SHIP-P3-JUDGE-SAMPLE-EMAIL (order 000001).

| Item | Ordered (PO) | Shipped (slip) | Counted (dock) | Slip vs PO (paperwork) | Dock vs slip (physical) | Dock vs PO |
| --- | ---: | ---: | ---: | --- | --- | --- |
| SKU-EMAIL-A | 11 | 13 | 10 | over-shipped by 2 | dock short of slip by 3 | short-received by 1 |
| SKU-EMAIL-B | 4 | 4 | 4 | matches | matches | matches |

Flagged items: SKU-EMAIL-A.

Sources:

- Slip work-orders/000001/packing-slip.csv (sha256 35d99ad8ef04089b9bd17f8ffa16c16d7c4484112ec89f2febc1533bf20f3c67)
- Purchase order records/PO-P3-JUDGE-SAMPLE-EMAIL/purchase-order.csv (sha256 8d915a2d1428cbb28dc87048afbeab6b6543ee9de05d3ef0b9b9df3723bde49a)
- Dock count records/PO-P3-JUDGE-SAMPLE-EMAIL/dock-count.csv (sha256 4707d5199b8d44e8af30bf1044c9ff5c30f1ef48d15f83bad35bd46fae39a120)
