# №27.4 — локальне симуляційне приймання

```sh
python BETA1-SIMULATOR/tests/test_integration_scenarios.py IntegrationTests.test_tablet_ten_simulated_missions
```

Потрібні Python і Flask. Сценарій запускає один loopback DEMO Backend та один simulator Owner з тимчасовим каталогом даних. Він використовує наявний Mission Controller через HTTP API і симуляційний адаптер, без serial, GPIO та фізичного Owner.

Кожна місія має окремі ARM, план HOME → 2 м → HOME, явний START та DISARM. Перевіряються завершення в HOME, нульова швидкість, підтверджений симулятором APPLY, відсутність pending і те, що обидва процеси продовжують працювати. Це інтеграційний тест API з токеном оператора, а не тест браузерного входу чи фізичного LIVE Control.
