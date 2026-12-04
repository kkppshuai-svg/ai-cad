# Civil mechanical design

Run `npm run mechanical:design -- --request request.json --step part.step` with the project CadQuery environment. Example request:

```json
{"drawing":"snap_lid","candidates":["battery_cradle","strain_relief_comb"],"scale":1.0,"cooling":0.009,"tolerance":0.004}
```

The drawing specifies the reference fixture. The rule expands supplied civil recipe families using the installation envelope, gives compatible seed candidates priority, then uses measured interface and dimensional failures to select a second trial if needed. Each accepted solid passes the geometric, shop and fixed fixture checks. The command returns nonzero when the two attempts fail. Compensation and cooling model the specified process; physical manufacturing is outside these checks. No model weights are required by this command.
